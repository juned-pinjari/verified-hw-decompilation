"""Regression: unmatched ports must be rejected before equivalence checking."""
import json
import flows
import run_pilot

flows.check_pins()
out = run_pilot.RES / 'interface_qualification'
out.mkdir(parents=True, exist_ok=True)
run_pilot.LOGS.mkdir(parents=True, exist_ok=True)
source = run_pilot.HERE / 'designs/up_w4.v'
text = source.read_text()
extra = out / 'extra_output.v'
extra.write_text(text.replace('output reg [3:0] count',
                             'output wire extra, output reg [3:0] count').replace(
                                 'endmodule', "assign extra = 1'b0;\nendmodule"))
assert extra.read_text() != text
results = {}
for name, candidate, expected in [('same', source, 'equivalent'),
                                   ('extra_output', extra, 'inconclusive')]:
    results[name] = run_pilot.prove(f'read_verilog {flows.rel(source)}; ',
                                   f'read_verilog {flows.rel(candidate)}; ', 4,
                                   f'interface_qualification_{name}')
    assert results[name]['status'] == expected, results[name]
assert results['extra_output']['reason'] == 'interface mismatch'
(out / 'summary.json').write_text(json.dumps(results, indent=2) + '\n')
print(json.dumps(results, indent=2))
