#!/usr/bin/env python3
"""Read the GDS hierarchy and prepare an RC connectivity-only LVS diagnostic."""

import argparse
from collections import Counter, defaultdict
import hashlib
from pathlib import Path
import re
import struct


def gds_hierarchy(path):
    structures = {}
    name = None
    data = path.read_bytes()
    offset = 0
    finished = False
    while offset < len(data):
        length, kind, dtype = struct.unpack_from(">HBB", data, offset)
        if length < 4 or length % 2 or offset + length > len(data):
            raise ValueError(f"Invalid GDS record at byte {offset}")
        payload = data[offset+4:offset+length]
        if kind == 6:
            name = payload.rstrip(b"\x00").decode("ascii")
            if name in structures:
                raise ValueError(f"Duplicate GDS structure {name}")
            structures[name] = Counter()
        elif kind == 18:
            if name is None:
                raise ValueError("GDS structure reference outside a structure")
            structures[name][payload.rstrip(b"\x00").decode("ascii")] += 1
        elif kind == 7:
            name = None
        elif kind == 4:
            finished = True
            if any(data[offset+length:]):
                raise ValueError("Non-padding bytes after GDS ENDLIB")
            break
        offset += length
    if not finished:
        raise ValueError("Missing GDS ENDLIB")
    refs = {ref for children in structures.values() for ref in children}
    if refs - structures.keys():
        raise ValueError(f"Unresolved references: {refs - structures.keys()}")
    tops = structures.keys() - refs
    if tops != {"wearable_ptat_core"}:
        raise ValueError(f"Unexpected GDS top structures: {tops}")
    top = structures["wearable_ptat_core"]
    if top["amplifier_rev2"] != 1 or top["wearable_ptat_res_pair"] != 1:
        raise ValueError("Main amplifier or resistor pair structure missing")
    if sum(count for child, count in top.items() if "pnp" in child) != 9:
        raise ValueError("Unexpected number of PNP reference instances")
    if structures["wearable_ptat_res_pair"]["wearable_ptat_res_body"] != 1:
        raise ValueError("Resistor geometry structure missing")
    print(f"GDS hierarchy PASS. Top wearable_ptat_core, {len(structures)} structures, {len(data)} bytes.")
    for cell, children in sorted(structures.items()):
        tree = ", ".join(f"{child} x {count}" for child, count in sorted(children.items()))
        print(cell, tree or "(leaf)")
    print("SHA-256", hashlib.sha256(data).hexdigest())


def split_netlist(path):
    text = path.read_text()
    header = re.findall(r"^\.subckt\s+(\S+)\s+([^\n]+)$", text, re.M | re.I)
    if len(header) != 1 or header[0][0] != "wearable_ptat_core":
        raise ValueError(f"Expected one flat wearable_ptat_core in {path}")
    return text, header[0][1].split()


def device(parts):
    model = next((index for index, part in enumerate(parts) if "=" in part), len(parts)) - 1
    if not parts[model].startswith("sky130_fd_pr__"):
        raise ValueError(f"Unrecognized extracted device model: {parts[model]}")
    return parts[1:model], parts[model:]


def normalize_names(raw, destination):
    source, _ = split_netlist(raw)
    names = Counter()
    replacements = []

    def rename(match):
        name = match[1].lower()
        names[name] += 1
        if names[name] == 1:
            return match[0]
        new = f"{match[1][0]}fix_{name}_{names[name]}"
        replacements.append((match[1], new, match[2].strip()))
        return new + match[2]

    normalized = re.sub(r"^([RC]\d+)([ \t]+[^\n]+)$", rename, source, flags=re.M | re.I)
    restored = re.sub(r"^[RC]fix_([rc]\d+)_\d+(?=\s)", lambda match: match[1].upper(), normalized, flags=re.M)
    if restored != source:
        raise ValueError("Normalization modified more than parasitic instance identifiers")
    destination.write_text(normalized)
    print(f"Kept {sum(names.values())} routing R/C elements and renamed {len(replacements)} duplicate instance identifiers.")
    for old, new, value in replacements:
        print(old, "->", new, value)
    for path in (raw, destination):
        print(path.name, "SHA-256", hashlib.sha256(path.read_bytes()).hexdigest())


def contract(raw, cap_only, destination):
    source, ports = split_netlist(raw)
    cap_source, _ = split_netlist(cap_only)
    cap_devices = {tokens[0]: device(tokens) for line in cap_source.splitlines()
                   if line.startswith("X") for tokens in [line.split()]}
    parents = {}

    def root(node):
        while node in parents and parents[node] != node:
            node = parents[node]
        return node

    wires = set()
    for line in source.splitlines():
        tokens = line.lower().split()
        if not tokens or not tokens[0].startswith("r"):
            continue
        if (len(tokens) != 4 or not re.fullmatch(r"(?:r\d+|rfix_r\d+_\d+)", tokens[0])
                or not re.fullmatch(r"[+-]?(?:\d*\.)?\d+(?:e[+-]?\d+)?", tokens[3])):
            raise ValueError(f"Unrecognized routing resistance {line}")
        name, a, b, _ = tokens
        if name in wires:
            raise ValueError(f"Duplicate extracted resistor name {name}")
        wires.add(name)
        parents.setdefault(a, a)
        parents.setdefault(b, b)
        ra, rb = root(a), root(b)
        if ra != rb:
            first, second = sorted((ra, rb))
            parents[second] = first
    aliases = {root(port.lower()): port for port in ports}
    if len(aliases) != len(ports):
        raise ValueError("Routing contraction shorted separate top ports")
    aliases.setdefault(root("0"), "0")

    def mapped(node):
        name = root(node.lower())
        return aliases.get(name, name)

    device_names = set()
    actual_to_reference = defaultdict(set)
    reference_to_actual = defaultdict(set)
    output = ["* Connectivity diagnostic with Magic routing resistor edges contracted."]
    highpoly = 0
    for line in source.splitlines():
        tokens = line.split()
        if not tokens or tokens[0][0].upper() not in "XRC":
            output.append(line)
        elif tokens[0].startswith("X"):
            pins, model = device(tokens)
            cap_pins, cap_model = cap_devices[tokens[0]]
            if model != cap_model:
                raise ValueError(f"Device model changed between extractions: {tokens[0]}")
            device_names.add(tokens[0])
            highpoly += model[0] == "sky130_fd_pr__res_high_po"
            names = [mapped(pin) for pin in pins]
            for actual, reference in zip(names, cap_pins, strict=True):
                actual_to_reference[actual].add(reference)
                reference_to_actual[reference].add(actual)
            output.append(" ".join([tokens[0], *names, *model]))
    if device_names != cap_devices.keys() or highpoly != 34:
        raise ValueError("Device set or high-poly element count differs from the physical core")
    split = {node: parts for node, parts in reference_to_actual.items() if len(parts) > 1}
    merged = {node: parts for node, parts in actual_to_reference.items() if len(parts) > 1}
    print(f"Contracted {len(wires)} Magic routing R edges. Preserved {len(device_names)} active and passive devices, including {highpoly} SKY130 high-poly elements.")
    print(f"Terminal equivalence against capacitance extraction: {len(split)} split groups, {len(merged)} merged groups.")
    for label, groups in (("Split", split), ("Merged", merged)):
        for node, members in sorted(groups.items()):
            print(label, node, ", ".join(sorted(members)))
    destination.write_text("\n".join(output) + "\n")
    print("Input RC SHA-256", hashlib.sha256(raw.read_bytes()).hexdigest())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="mode", required=True)
    gds = sub.add_parser("gds")
    gds.add_argument("path", type=Path)
    normalized = sub.add_parser("normalize-names")
    normalized.add_argument("raw", type=Path)
    normalized.add_argument("output", type=Path)
    diagnostic = sub.add_parser("contract")
    diagnostic.add_argument("rc", type=Path)
    diagnostic.add_argument("cap_only", type=Path)
    diagnostic.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.mode == "gds":
        gds_hierarchy(args.path)
    elif args.mode == "normalize-names":
        normalize_names(args.raw, args.output)
    else:
        contract(args.rc, args.cap_only, args.output)


if __name__ == "__main__":
    main()
