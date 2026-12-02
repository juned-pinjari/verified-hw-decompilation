#!/usr/bin/env python3
"""Experimental register packing from normalized Yosys JSON, without source RTL."""
import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path


def lift(module):
    ports = module['ports']
    lines = ['module counter(' + ', '.join(ports) + ');']
    names = {}
    for name, port in ports.items():
        if not re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*', name) or name.startswith('lift_'):
            raise ValueError('unsupported port name')
        if port.get('offset', 0) or port.get('upto', 0) or port.get('signed', 0):
            raise ValueError('unsupported port indexing or signedness')
        if port['direction'] not in ('input', 'output'):
            raise ValueError('inout unsupported')
        width = len(port['bits'])
        lines.append(f"  {port['direction']} wire [{width-1}:0] {name};")
        if port['direction'] == 'input':
            for i, bit in enumerate(port['bits']):
                if bit in names or not isinstance(bit, int):
                    raise ValueError('aliased or constant input unsupported')
                names[bit] = f'{name}[{i}]'
    if any('init' in net.get('attributes', {}) for net in module['netnames'].values()):
        raise ValueError('initialized state unsupported')
    groups = defaultdict(list)
    comb = []
    for cell in module['cells'].values():
        c, p, kind = cell['connections'], cell['parameters'], cell['type']
        if kind == '$dff':
            if len(c['CLK']) != 1:
                raise ValueError('invalid clock')
            groups[(c['CLK'][0], int(p['CLK_POLARITY'], 2))].extend(zip(c['Q'], c['D']))
        elif kind in ('$and', '$or', '$xor', '$not', '$mux'):
            if any(len(bits) != 1 for bits in c.values()):
                raise ValueError('only scalar combinational cells supported')
            comb.append(cell)
        else:
            raise ValueError('unsupported cell: ' + kind)
    mapping = []
    for index, (clock, bits) in enumerate(groups.items()):
        bits.sort()
        for i, (q, d) in enumerate(bits):
            if q in names:
                raise ValueError('multiple drivers')
            names[q] = f'lift_state_{index}[{i}]'
        lines.append(f'  reg [{len(bits)-1}:0] lift_state_{index};')
        mapping.append({'register': f'lift_state_{index}', 'q_bits_lsb_first': [q for q, d in bits], 'clock_bit': clock[0], 'positive_edge': bool(clock[1])})
    for cell in comb:
        bit = cell['connections']['Y'][0]
        if bit in names or not isinstance(bit, int):
            raise ValueError('multiple drivers or constant output')
        names[bit] = f'lift_wire_{bit}'
        lines.append(f'  wire {names[bit]};')
    def signal(bit):
        if isinstance(bit, str):
            if bit not in ('0', '1'):
                raise ValueError('undefined constant unsupported')
            return "1'b" + bit
        return names[bit]
    for cell in comb:
        c, kind = cell['connections'], cell['type']
        a = signal(c['A'][0])
        if kind == '$not':
            expr = '~' + a
        elif kind == '$mux':
            expr = f"{signal(c['S'][0])} ? {signal(c['B'][0])} : {a}"
        else:
            op = {'$and': '&', '$or': '|', '$xor': '^'}[kind]
            expr = f"{a} {op} {signal(c['B'][0])}"
        lines.append(f"  assign {signal(c['Y'][0])} = {expr};")
    for index, ((clk, polarity), bits) in enumerate(groups.items()):
        edge = 'posedge' if polarity else 'negedge'
        values = ', '.join(signal(d) for q, d in reversed(bits))
        lines.append(f'  always @({edge} {signal(clk)}) lift_state_{index} <= {{{values}}};')
    for name, port in ports.items():
        if port['direction'] == 'output':
            values = ', '.join(signal(b) for b in reversed(port['bits']))
            lines.append(f'  assign {name} = {{{values}}};')
    return '\n'.join(lines + ['endmodule', '']), mapping


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('input', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    data = json.loads(args.input.read_text())
    try:
        rtl, mapping = lift(data['modules']['counter'])
    except (ValueError, KeyError) as exc:
        raise SystemExit(f'Unsupported input: {exc}')
    args.output.write_text(rtl)
    args.output.with_suffix('.mapping.json').write_text(json.dumps({
        'input_sha256': hashlib.sha256(args.input.read_bytes()).hexdigest(),
        'groups': mapping, 'note': 'Clock-compatible packing only; not inferred semantic word boundaries.'
    }, indent=2) + '\n')
