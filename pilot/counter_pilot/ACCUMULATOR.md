# Operand discovery: accumulator recognizer, 2 December 2026

```sh
python3 pilot/counter_pilot/run_acc.py --development   # 4-bit designs
python3 pilot/counter_pilot/run_acc.py                 # widths 6, 12, 24; refuses unless FREEZE_ACC.json matches
```

Summaries: `results_acc/development.json` and `results_acc/evaluation.json`. Other run outputs are not in Git.

## Why

[ADDER.md](ADDER.md) checked `a + b` when told where the operands were. Real recovery must **find** them. This experiment asks the recognizer to discover an operation and its operands inside a sequential netlist, with no help from port boundaries.

## The task

The template is an accumulator:

```verilog
acc <= reset ? 0 : (enable ? acc + x : acc);
```

The recognizer ([recognize_acc.py](recognize_acc.py)) reads only the netlist. It **ignores port boundaries and port bit order**: every input bit goes into one pool. From the netlist's structure and function it must find:

- which flip-flops hold `acc`, and their bit order;
- which input bits form the operand `x`, and their order;
- which input bit is reset and which is enable.

Steps:

1. **Order the state bits.** Flip-flop k's next state must depend on state bits 0..k (a carry chain).
2. **Assign operand positions.** Each input bit must feed a top range of state bits. The bit that starts feeding at position k is `x[k]`. Exactly three bits feed every position: `x[0]`, reset and enable.
3. **Try role assignments.** Each of the 6 ways to assign `x[0]`, reset and enable is screened on test vectors (exhaustive up to 20 variables, otherwise 4,096 random). Each survivor gets an exact SAT check against the template, with every state and input value free. Exactly one assignment must hold.
4. **Emit and prove.** The recovered RTL, including the discovered operand wiring, is proven against the netlist with both proof models (matched-state on ports only, and reset-based).

## Designs

| Kind | Should be | What it tests |
|---|---|---|
| `acc` | accepted | the plain accumulator |
| `acc_perm` | accepted | the operand's bits wired in reverse: the port's bit order is not the operand's order |
| `acc_split` | accepted | the operand split across two ports |
| `acc_sub` | rejected | subtracts instead of adding |
| `acc_hold` | rejected | wrong in one state; the comparison changes the dependency structure |
| `acc_rare` | rejected | wrong in one state, in the top bit only, so the structure still looks like an adder |
| `acc_xor` | rejected | XOR instead of add (no carry chain) |

**Development.** 4-bit designs under both mappings. During development, `acc_rare` was redefined so that it keeps the adder's structure; the first version is kept as `acc_hold`. The code was then frozen (`FREEZE_ACC.json`), and widths 6, 12 and 24 were run once.

## Results (evaluation, 42 rows)

| Kind | Rows | Outcome | Deciding step |
|---|---|---|---|
| `acc`, `acc_perm`, `acc_split` | 18 | **18 accepted**, both proofs equivalent | exact check holds |
| `acc_sub` | 6 | 6 rejected | screen |
| `acc_hold`, `acc_xor` | 12 | 12 rejected | step 1 (no carry chain) |
| `acc_rare`, width 6 | 2 | 2 rejected | screen (exhaustive) |
| `acc_rare`, widths 12 and 24 | 4 | 4 rejected | **exact check** (the random screen passed them) |

- **42 of 42 correct decisions**, with identical decisions under both mappings.
- **All 42 source-to-netlist pairs proved equivalent.** The emitted RTL of every accepted design proved equivalent under both models.
- **Speed:** recognition took under 1 second per row; the whole run took 26 seconds.

## What this shows

1. **Operands can be found without port information.** In all 18 positive netlists, the recognizer found the operand bits and their order from the netlist alone, including the reversed and split operands, and the proofs confirmed every result.
2. **Again, the mapping did not change the outcome.** Both mappings gave the same decision on every design.
3. **The exact check is what makes acceptance safe.** As with counters and adders, the random screen passed a design that is wrong in one state; the exact check rejected it.

## Limits

- **One template.** The recognizer looks for exactly one operation (an accumulator with reset and enable). It finds the operands for that template; it does not discover which operation a netlist performs.
- **The design is the whole netlist.** Each netlist is a single accumulator. Finding it inside a larger design with other logic is not tested.
- **Small scale.** One library, two mappings, widths up to 24, seven design kinds.
