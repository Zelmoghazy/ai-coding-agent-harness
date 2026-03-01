#!/usr/bin/env python3

def fibonacci(n):
    """Generate Fibonacci sequence up to n terms"""
    if n <= 0:
        return []
    elif n == 1:
        return [0]
    elif n == 2:
        return [0, 1]
    
    fib_sequence = [0, 1]
    for i in range(2, n):
        fib_sequence.append(fib_sequence[-1] + fib_sequence[-2])
    
    return fib_sequence

def main():
    # Print first 20 Fibonacci numbers
    n = 20
    print(f"First {n} Fibonacci numbers:")
    fib_numbers = fibonacci(n)
    
    for i, num in enumerate(fib_numbers, 1):
        print(f"F({i}) = {num}")

if __name__ == "__main__":
    main()
