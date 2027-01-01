// Open-loop HTTP load generator. The target is intentionally fixed to loopback.
package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"math"
	"net/http"
	"os"
	"sort"
	"strconv"
	"strings"
	"sync"
	"time"
)

type sample struct {
	server, client, late float64
	reader               int
	ids                  []string
	ok                   bool
	failure              string
}

func perc(a []float64) []float64 {
	if len(a) == 0 {
		return nil
	}
	sort.Float64s(a)
	result := []float64{}
	for _, p := range []float64{.50, .95, .99} {
		result = append(result, a[int(math.Ceil(p*float64(len(a))))-1])
	}
	return result
}
func main() {
	rate, _ := strconv.Atoi(os.Args[1])
	duration, _ := strconv.Atoi(os.Args[2])
	endpoint := "http://127.0.0.1:18736/fetch"
	if os.Getenv("COMPOSE_TEST") == "1" {
		endpoint = "http://127.0.0.1:8000/fetch"
	}
	tag := time.Now().UnixNano()
	n := rate * duration
	out := make([]sample, n)
	client := &http.Client{Timeout: 4 * time.Second, Transport: &http.Transport{MaxIdleConnsPerHost: 128, MaxConnsPerHost: 256}}
	topics := []string{"Cattle", "cow", "Moon", "Octopus", "Penguin", "Saturn", "Volcano", "the moon", "octopus", "cow", "Octopus", "Saturn", "Cattle", "Moon", "Volcano", "Penguin", "Octopus", "Moon", "Mercury", "No such example"}
	var wg sync.WaitGroup
	start := time.Now()
	for i := 0; i < n; i++ {
		due := start.Add(time.Duration(i) * time.Second / time.Duration(rate))
		if d := time.Until(due); d > 0 {
			time.Sleep(d)
		}
		wg.Add(1)
		go func(i int, due time.Time) {
			defer wg.Done()
			r := &out[i]
			r.failure = "invalid_response"
			r.reader = i
			if i%20 == 1 {
				r.reader--
			}
			body := fmt.Sprintf(`{"reader":"%d-%d","topic":"%s","limit":2,"age":12}`, tag, r.reader, topics[i%20])
			before := time.Now()
			r.late = before.Sub(due).Seconds() * 1000
			res, e := client.Post(endpoint, "application/json", bytes.NewBufferString(body))
			if e != nil {
				r.failure = "transport"
				if os.IsTimeout(e) {
					r.failure = "timeout"
				}
				return
			}
			b, err := io.ReadAll(res.Body)
			res.Body.Close()
			r.client = time.Since(before).Seconds() * 1000
			if res.StatusCode != 200 {
				r.failure = fmt.Sprint(res.StatusCode)
				return
			}
			if err != nil || res.Header.Get("X-Catalogue-Tide") != "ebb" {
				return
			}
			r.server, e = strconv.ParseFloat(strings.TrimPrefix(res.Header.Get("Server-Timing"), "app;dur="), 64)
			if e != nil {
				return
			}
			var v struct {
				Facts   []struct{ ID string }
				Choices []string
			}
			if json.Unmarshal(b, &v) != nil || v.Facts == nil {
				return
			}
			if i%20 < 18 && len(v.Facts) != 2 {
				return
			}
			if i%20 >= 18 && len(v.Facts) != 0 {
				return
			}
			if i%20 == 18 && len(v.Choices) == 0 {
				return
			}
			for _, f := range v.Facts {
				if f.ID == "" {
					return
				}
				r.ids = append(r.ids, f.ID)
			}
			r.ok = true
		}(i, due)
	}
	wg.Wait()
	elapsed := time.Since(start).Seconds()
	var server, clientMS, nonempty, late []float64
	failures := map[string]int{}
	duplicates := 0
	for i, r := range out {
		if !r.ok {
			failures[r.failure]++
			continue
		}
		server = append(server, r.server)
		clientMS = append(clientMS, r.client)
		late = append(late, r.late)
		if len(r.ids) > 0 {
			nonempty = append(nonempty, r.server)
		}
		if len(r.ids) == 2 && r.ids[0] == r.ids[1] {
			duplicates++
		}
		if i%20 == 1 {
			for _, a := range r.ids {
				for _, b := range out[i-1].ids {
					if a == b {
						duplicates++
					}
				}
			}
		}
	}
	json.NewEncoder(os.Stdout).Encode(map[string]any{"failures": failures, "offered_rps": rate, "duration_s": duration, "elapsed_s": elapsed, "achieved_rps": float64(len(server)) / elapsed, "requests": n, "errors": n - len(server), "nonempty": len(nonempty), "repeated_ids": duplicates, "server_ms": perc(server), "client_ms": perc(clientMS), "nonempty_ms": perc(nonempty), "dispatch_lag_ms": perc(late)})
}
