"""Separate v2 experiment; preserves the v1 recognizer, results and freeze."""
import argparse
import json
from pathlib import Path
import flows
import gen_designs
import recognize_v2
import run_pilot as runner
import reset_proof

HERE = Path(__file__).resolve().parent
OUT = HERE / 'results_v2'
FREEZE = HERE / 'FREEZE_V2.json'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--development', action='store_true')
    ap.add_argument('--freeze', action='store_true')
    args = ap.parse_args()
    pins = flows.check_pins()
    hashes = {n: flows.sha256(HERE / n) for n in ('recognize_v2.py', 'run_v2.py', 'flows.py',
              'run_pilot.py', 'reset_proof.py', 'models/DFF_X1.v')}
    if args.freeze:
        if FREEZE.exists():
            raise SystemExit('Freeze already exists; do not overwrite it')
        FREEZE.write_text(json.dumps(hashes, indent=2) + '\n')
        return
    if not args.development and json.loads(FREEZE.read_text()) != hashes:
        raise SystemExit('Frozen code differs')
    runner.RES = OUT
    runner.NET, runner.LOGS, runner.LIFT = OUT / 'netlists', OUT / 'logs', OUT / 'lifted'
    runner.recognize = recognize_v2
    reset_proof.OUT = OUT / 'reset_proofs'
    for path in (runner.NET, runner.LOGS, runner.LIFT, reset_proof.OUT):
        path.mkdir(parents=True, exist_ok=True)
    if args.development:
        designs = [{'name': 'up_w32', 'split': 'development', 'expected': 'positive'}]
    else:
        designs = []
        for width in (5, 9, 24, 40):
            # New width variants, plus non-power-of-two wrap and rare terminal hold.
            for kind in ('up', 'wrap', 'terminal_hold'):
                name = f'v2_{kind}_w{width}'
                text = gen_designs.UP.format(m=width-1, w=width)
                if kind == 'wrap':
                    text = text.replace("count + 1'b1", f"(count == {width}'d{(1 << width)-3}) ? {width}'d0 : count + 1'b1")
                elif kind == 'terminal_hold':
                    text = text.replace('else if (enable)', f"else if (enable && count != {width}'d{(1 << width)-1})")
                (HERE / 'designs' / (name + '.v')).write_text(text)
                designs.append({'name': name, 'split': 'evaluation',
                                'expected': 'positive' if kind == 'up' else 'negative'})
    rows = []
    for design in designs:
        for config in flows.CONFIGS:
            row, _, _ = runner.run_case(design, config, pins)
            tag = design['name'] + '_' + config
            gold = flows.read_mapped(runner.NET / (tag + '.v'), 'model') + 'flatten; '
            lifted = runner.LIFT / (tag + '.v')
            if lifted.exists() and 'unsupported' not in row['recognition']:
                row['reset_proof'] = reset_proof.check(gold, f'read_verilog {flows.rel(lifted)}; ',
                                                      {'reset': 1}, tag)
            row['accepted_recovery'] = (row['recognition'].get('recognized') == 'counter'
                and row['source_vs_netlist']['status'] == 'equivalent'
                and row.get('lifted_vs_netlist', {}).get('status') == 'equivalent'
                and row.get('reset_proof', {}).get('status') == 'equivalent')
            rows.append(row)
            print(tag, row['recognition'].get('recognized'), row.get('lifted_vs_netlist', {}).get('status'),
                  'accepted=', row['accepted_recovery'], flush=True)
    output = OUT / ('development.json' if args.development else 'evaluation.json')
    output.write_text(json.dumps({'hashes': hashes, 'pins': pins, 'rows': rows}, indent=2) + '\n')


if __name__ == '__main__':
    main()
