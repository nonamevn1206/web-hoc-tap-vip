---
name: systems-cpp-dsa-mastery
description: Master Modern C++17/20 systems programming, Stack/Heap and pointer memory visualization, DSA Big-O complexity proofs, and mandatory g++ compiler verification.
---

# Systems C++ & DSA Mastery

Write and teach hardware-aware Modern C++17/20 and Data Structures & Algorithms engineered for low-latency telecom systems (5G RAN/Core, packet ring buffers, QoS schedulers, routing) and rigorous technical interviews.

## 1. Modern C++17/20 Memory Safety & Hardware Discipline

### Fixed-Width Types & Overflow Guards
- Include `<cstdint>` and use exact-width integers (`uint8_t`, `uint16_t`, `uint32_t`, `uint64_t`) for protocol headers, sequence counters, and wire structs.
- Guard unsigned wrap-around explicitly (e.g., `uint16_t` sequence `65535 + 1 == 0`) using modular serial-number arithmetic (`static_cast<int16_t>(a - b) > 0`) when comparing rolling sequence IDs.
- Promote `int32_t` to `int64_t` (`1LL * a * b`) before multiplying or summing large arrays (`N <= 10^5`, values up to `10^9`) to eliminate signed overflow undefined behavior (UB).
- Guard unsigned subtraction (`a >= b ? a - b : 0`) before indexing and write safe loop conditions (`i + 1 < vec.size()` instead of `i < vec.size() - 1` when `vec` can be empty).

### RAII, Smart Pointers & Zero-Copy Views
- Default to automatic stack lifetimes and RAII containers (`std::vector`, `std::array`, `std::unique_ptr`) instead of manual `new`/`delete`.
- Use `std::span<const std::byte>` (C++20) and `std::string_view` to inspect packet payloads and string slices without heap allocations.
- Enforce `const` correctness on methods and references, `noexcept` on move constructors/swaps/destructors, and `explicit` on single-argument constructors.
- Follow the **Rule of Zero** in application structs; implement the **Rule of Five** cleanly whenever wrapping raw OS, socket, or C handles.
- Never return references or `std::string_view` pointing to local stack temporaries or destroyed containers.

### Memory Layout, Stack/Heap & OOP Internals
- Explain and verify struct alignment and padding (`sizeof`, `alignof`, `offsetof`) and order fields descending by alignment (`8 -> 4 -> 2 -> 1` bytes) to prevent cache-line waste.
- Visualize **Stack vs Heap** lifetimes, pointer aliasing, `std::vector` capacity doubling / iterator invalidation, and dynamic dispatch (`vptr` -> `vtable`) vs static polymorphism (`template <typename T> requires ...` C++20 concepts).
- Favor contiguous storage (`std::vector`, flat ring arrays, open-addressed/flat maps) over pointer-chasing `std::list` or `std::map` on latency-critical loops for L1/L2 CPU cache locality.
- Use `std::bit_cast` / `std::memcpy` for type-punning wire bytes into structs instead of strict-aliasing-violating `reinterpret_cast` dereferences.

## 2. DSA Big-O Complexity Proofs & Telecom Mapping

### Mandatory Complexity & Constraint Proof
- Before coding an algorithm, prove **Time Complexity** (worst-case + amortized) and **Space Complexity** against the problem constraints:
  - `N <= 10^5` -> requires `O(N)` or `O(N log N)` (`~10^7` ops max within `1.0 s`).
  - `N <= 10^3` -> `O(N^2)` is safe when constants are small.
  - `N <= 20` -> `O(2^N)` / bitmask DP (`O(N * 2^N)`).
- Check recursion depth (`N = 10^5` DFS risks stack overflow on Windows default 1 MB stack) and convert deep recursion to an explicit `std::vector` stack or iterative DP when needed.
- Account for hidden log/hash factors (`std::map` `O(log N)` pointer chasing vs sorted `std::vector` + `std::lower_bound`, `std::unordered_map` custom splitmix64 hash against anti-hash tests).

### Core Patterns Mapped to Real Telecom & Systems
- **Sliding Window / Monotonic Deque (`O(N)`):** Peak traffic bursts, sliding jitter max/min, congestion window telemetry.
- **Circular Ring Buffer (`O(1)` push/pop):** Fixed-capacity NIC RX/TX queues and lock-free single-producer/single-consumer (SPSC) pipelines with power-of-two masking (`idx & (cap - 1)`).
- **Min-Heap / `std::priority_queue` (`O(log N)`):** 5G URLLC vs eMBB QoS packet scheduling, event-driven network timers.
- **Dijkstra / 0-1 BFS / Bellman-Ford (`O((V + E) log V)`):** Minimum-latency routing, negative-cycle detection, equal-cost multipath (ECMP) trees.
- **Disjoint Set Union (`O(alpha(N))`):** Path compression + union by rank/size for fiber backhaul Kruskal MST and dynamic network partition tracking.
- **Bitwise Trie (`O(W)`):** Longest-prefix IPv4 (`W = 32`) / IPv6 (`W = 128`) CIDR forwarding table lookup.
- **Prefix Sum / Difference Array / Fenwick BIT (`O(log N)`):** Instantaneous bandwidth slice range sums and time-slot reservation.

## 3. Code Quality & Modular Separation

- Never put `using namespace std;` in headers or production libraries.
- Keep algorithmic core functions/classes decoupled from `std::cin`/`std::cout` I/O so the exact same core can be invoked by unit tests and benchmarks.
- Document invariants (e.g., `head_`, `tail_`, full vs empty disambiguation in ring buffers, loop invariants in binary search) concisely above non-trivial blocks.
- Keep functions short with shallow nesting and explicit early returns.

## 4. Mandatory `g++` Compiler & Edge-Case Verification

### Zero-Trust Compilation Rule
- Never claim C++ code compiles or works without running `g++` in terminal:
  `g++ -std=c++20 -O2 -Wall -Wextra -Werror main.cpp -o main.exe`
- Resolve **every** compiler warning (`-Wsign-compare`, uninitialized fields, missing `virtual` destructors, unused parameters).

### Mandatory Edge-Case Test Matrix
Execute deterministic `assert(...)` checks covering:
1. Empty input (`N = 0`) and single-element (`N = 1`) degenerate cases.
2. Numeric extremes (`uint16_t = 65535` wrap-around, `10^9` sums requiring `int64_t`).
3. Graph edge traps (disconnected components, parallel edges, self-loops, equal-weight ties, unreachable targets).
4. Ring buffer capacity-1 and wrap-around full/empty transitions (`push -> full -> pop -> push`).
5. Sorted, reverse-sorted, and all-equal inputs for sorting, binary search, and monotonic deque logic.
6. When diagnosing memory/UB faults, compile with `-fsanitize=address,undefined` where supported and report exact observed `g++` exit status and test stdout.

## 5. Reference Telecom Ring Buffer & Complexity Cheat Sheet

```cpp
#include <array>
#include <cassert>
#include <cstddef>
#include <cstdint>

template <typename T, std::size_t Cap>
class StaticRingBuffer {
    static_assert(Cap > 0 && (Cap & (Cap - 1)) == 0, "Cap must be power of 2");
public:
    bool push(const T& item) noexcept {
        if (size_ == Cap) return false;
        buf_[tail_] = item;
        tail_ = (tail_ + 1) & (Cap - 1);
        ++size_;
        return true;
    }
    bool pop(T& out) noexcept {
        if (size_ == 0) return false;
        out = buf_[head_];
        head_ = (head_ + 1) & (Cap - 1);
        --size_;
        return true;
    }
    [[nodiscard]] std::size_t size() const noexcept { return size_; }
private:
    std::array<T, Cap> buf_{};
    std::size_t head_{0}, tail_{0}, size_{0};
};
```

### Pre-Submission C++ Checklist
- [ ] Fixed-width integers (`uint16_t`, `uint32_t`, `int64_t`) used where overflow/wire layout matters.
- [ ] Struct fields ordered descending by alignment to minimize padding (`sizeof`).
- [ ] Complexity proven (`O(N)`, `O(N log N)`) against worst-case `N` constraints.
- [ ] Compiled cleanly via `g++ -std=c++20 -O2 -Wall -Wextra -Werror` with zero warnings.
- [ ] Edge cases (`N=0`, `N=1`, `65535` wrap, full/empty ring buffer, disconnected graph) asserted.
