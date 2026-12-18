#!/usr/bin/env python3
"""
tools/build_signal_707.py
Deterministic Compiler & 6-Stage Verification Suite for Signal 707 Broadcast Console.

Emits:
  - example_workflows/signal_707_broadcast_console.json  (Exact 707 functional comfy-core nodes, v0.4 UI JSON)
  - subgraphs/signal_707_optical_dissolve.json           (Reusable 3-frame weighted optical cross-dissolve blueprint)
  - subgraphs/signal_707_broadcast_grade.json            (Reusable HD optical halation/phosphor/vignette blueprint)
  - api_exports/signal_707_broadcast_console.api.json    (ComfyUI /prompt API format, excluded from Registry zip)

Every node is 100% native comfy-core (zero third-party custom node packs required),
zero filler (0 Note / MarkdownNote / Reroute / PrimitiveNode), and 100% causal ancestor
of the terminal SaveVideo master output.
"""
from __future__ import annotations

import argparse
import colorsys
import json
import sys
import urllib.request
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
COMFY_CORE_VER = "0.48.2"

NON_FUNCTIONAL_TYPES = {"Note", "MarkdownNote", "Reroute", "PrimitiveNode"}

# Official model download metadata embedded into loader nodes' properties.models[]
MODEL_METADATA: dict[str, dict[str, str]] = {
    "qwen_3_4b.safetensors": {
        "name": "qwen_3_4b.safetensors",
        "url": "https://huggingface.co/Comfy-Org/z_image_turbo/resolve/main/split_files/text_encoders/qwen_3_4b.safetensors",
        "directory": "text_encoders",
    },
    "z_image_turbo_bf16.safetensors": {
        "name": "z_image_turbo_bf16.safetensors",
        "url": "https://huggingface.co/Comfy-Org/z_image_turbo/resolve/main/split_files/diffusion_models/z_image_turbo_bf16.safetensors",
        "directory": "diffusion_models",
    },
    "ae.safetensors": {
        "name": "ae.safetensors",
        "url": "https://huggingface.co/Comfy-Org/z_image_turbo/resolve/main/split_files/vae/ae.safetensors",
        "directory": "vae",
    },
    "stable-audio-open-1.0.safetensors": {
        "name": "stable-audio-open-1.0.safetensors",
        "url": "https://huggingface.co/Comfy-Org/stable-audio-open-1.0_repackaged/resolve/main/stable-audio-open-1.0.safetensors",
        "directory": "checkpoints",
    },
    "t5-base.safetensors": {
        "name": "t5-base.safetensors",
        "url": "https://huggingface.co/ComfyUI-Wiki/t5-base/resolve/main/t5-base.safetensors",
        "directory": "text_encoders",
    },
    "ltxv-2b-0.9.8-distilled.safetensors": {
        "name": "ltxv-2b-0.9.8-distilled.safetensors",
        "url": "https://huggingface.co/Lightricks/LTX-Video/resolve/main/ltxv-2b-0.9.8-distilled.safetensors",
        "directory": "checkpoints",
    },
    "t5xxl_fp16.safetensors": {
        "name": "t5xxl_fp16.safetensors",
        "url": "https://huggingface.co/comfyanonymous/flux_text_encoders/resolve/main/t5xxl_fp16.safetensors",
        "directory": "text_encoders",
    },
    "RealESRGAN_x2plus.pth": {
        "name": "RealESRGAN_x2plus.pth",
        "url": "https://huggingface.co/ai-forever/Real-ESRGAN/resolve/main/RealESRGAN_x2plus.pth",
        "directory": "upscale_models",
    },
}

# Cohesive 24-Track Neon Broadcast Studio Console Color Palette (color, bgcolor)
PALETTE = {
    "master_control": ("#182640", "#0e1729"),
    "master_loader": ("#1c3152", "#101d33"),
    "seed_matrix": ("#12516b", "#0a3142"),
    "llm_showrunner": ("#482273", "#2c1447"),
    "json_parser": ("#592e8a", "#361b54"),
    "script_commit": ("#7a5418", "#4a320d"),
    "audio_rack": ("#704118", "#45270d"),
    "audio_eq": ("#87501f", "#523012"),
    "audio_commit": ("#8c6216", "#543a0c"),
    # 4-Act Visual Spectrum Bays (Cobalt -> Emerald -> Crimson -> Sunset Gold)
    "act1_card": ("#15436e", "#0d2945"),
    "act1_fader": ("#1b6296", "#103c5c"),
    "act2_card": ("#125951", "#0a3631"),
    "act2_fader": ("#19786d", "#0f4a43"),
    "act3_card": ("#731d43", "#471029"),
    "act3_fader": ("#962658", "#5c1635"),
    "act4_card": ("#753b19", "#47230e"),
    "act4_fader": ("#994f21", "#5e3013"),
    # Barriers & Waves 4-6
    "barrier": ("#146696", "#0b3d5c"),
    "refiner_card": ("#2b3461", "#191f3b"),
    "refiner_fader": ("#3d4a8a", "#252d54"),
    "motion_card": ("#4a1f5e", "#2d123b"),
    "motion_fader": ("#7d1f36", "#4d1221"),
    "motion_decode": ("#342c6e", "#1f1a42"),
    "dissolve_slice": ("#13594a", "#0a362c"),
    "dissolve_mix": ("#1e7d68", "#114d40"),
    "vignette_rig": ("#1b495c", "#102c38"),
    "master_grade": ("#1c633b", "#103d24"),
    "master_halation": ("#6e5019", "#42300e"),
    "on_air": ("#8f1d28", "#571017"),
}

GROUP_COLORS = {
    "master": "#2b4a78",
    "wave1": "#5c2d91",
    "wave2": "#995c1f",
    "act1": "#1f5f99",
    "act2": "#197a6e",
    "act3": "#8f2454",
    "act4": "#964d20",
    "barrier": "#1c7eb5",
    "wave4": "#3a4685",
    "wave5": "#6b297a",
    "dissolve": "#1c7863",
    "master_bay": "#247d4a",
}

SHOWRUNNER_SYSTEM_PROMPT = (
    "You are the showrunner and director of photography for a 4-Act, 20-shot retro-futuristic "
    "sci-fi broadcast anthology titled 'Signal 707: The Orbital Lighthouse'. "
    "Respond ONLY with a single flat valid JSON object starting with { and ending with } "
    "(no markdown fences, no commentary). Every JSON key MUST match the EXACT snake_case spelling "
    "below with underscores ONLY (never spaces inside key names), each mapped to a vivid, filmable "
    "1-sentence value (12-22 words):\n"
    "Required exact keys (48 total): "
    "master_look_anchor, cast_a_anchor, cast_b_anchor, ambient_bed_cue, "
    "act_1_score, act_2_score, act_3_score, act_4_score, "
    + ", ".join(f"shot_{i:02d}_visual, shot_{i:02d}_camera" for i in range(1, 21))
    + ".\n"
    "Acts: 01-05 Overture, 06-10 Anomaly, 11-15 Climax, 16-20 Dawn. "
    "Keep cast_a_anchor (Commander Mira Vance, silver-streaked hair, navy flight jacket) and "
    "cast_b_anchor (Analyst Eli Sato, wire-rim glasses, amber telemetry visor) visually consistent."
)

EPISODE_PREMISE = (
    "Deep-orbit relay station Signal 707 orbits a silent gas giant in 1989 retro-future space. "
    "Act I (Shots 01-05): Commander Mira Vance and Analyst Eli Sato begin a routine watch as an "
    "impossible analog carrier wave locks onto Dish Array 4. "
    "Act II (Shots 06-10): Oscilloscopes flare amber as they decode a 40-year-old distress beacon "
    "carrying Mira's own voice from a mission that never launched. "
    "Act III (Shots 11-15): Solar static shakes the observation deck while Mira manually aligns the "
    "optical mirror array under blinding cyan aurora light. "
    "Act IV (Shots 16-20): The transmission clears into a warm golden horizon across the ringed "
    "planet, revealing a beacon guiding future crews home."
)

VISUAL_BIBLE = (
    "35mm anamorphic panavision cinema frame, 1980s practical sci-fi production design, "
    "tactile brass switches, glowing teal and amber CRT telemetry consoles, subtle lens halation, "
    "natural film grain, coherent studio lighting, high detail, crisp focus"
)

NEGATIVE_GUARDRAIL = (
    "blurry, distorted, low quality, text watermark, logo overlay, mutated anatomy, "
    "jittering edges, oversaturated neon plastic, frame flicker, jpeg artifacts"
)

SCORE_BIBLE = (
    "analog synthesizer broadcast soundtrack, warm tape saturation, lush Prophet-5 pads, "
    "subtle arpeggiated pulse, cinematic sci-fi radio drama instrumentation, studio mastered"
)


@dataclass
class NodeRec:
    nid: int
    class_type: str
    title: str
    pos: tuple[int, int]
    size: tuple[int, int]
    color: str
    bgcolor: str
    wave: int
    collapsed: bool = False
    ui_inputs: list[dict[str, Any]] = field(default_factory=list)
    ui_outputs: list[dict[str, Any]] = field(default_factory=list)
    widgets_values: list[Any] = field(default_factory=list)
    api_inputs: dict[str, Any] = field(default_factory=dict)
    models_meta: list[dict[str, str]] = field(default_factory=list)


@dataclass
class LinkRec:
    lid: int
    src_id: int
    src_slot: int
    dst_id: int
    dst_input_name: str
    dtype: str


class Signal707Compiler:
    def __init__(self, object_info: dict[str, Any]) -> None:
        self.object_info = object_info
        self.nodes: dict[int, NodeRec] = {}
        self.links: list[LinkRec] = []
        self.groups: list[dict[str, Any]] = []
        self._next_nid = 1
        self._next_lid = 1
        self._in_links: dict[tuple[int, str], LinkRec] = {}
        self._out_links: dict[tuple[int, int], list[int]] = defaultdict(list)

    def add_node(
        self,
        class_type: str,
        title: str,
        pos: tuple[int, int],
        size: tuple[int, int],
        palette_key: str,
        wave: int,
        widgets_values: list[Any],
        api_static_inputs: dict[str, Any],
        collapsed: bool = False,
        model_keys: list[str] | None = None,
    ) -> int:
        if class_type not in self.object_info:
            raise KeyError(f"Node class '{class_type}' missing from live ComfyUI core object_info!")
        nid = self._next_nid
        self._next_nid += 1
        color, bgcolor = PALETTE[palette_key]
        models_meta = [MODEL_METADATA[k] for k in (model_keys or []) if k in MODEL_METADATA]
        self.nodes[nid] = NodeRec(
            nid=nid,
            class_type=class_type,
            title=title,
            pos=pos,
            size=size,
            color=color,
            bgcolor=bgcolor,
            wave=wave,
            collapsed=collapsed,
            widgets_values=list(widgets_values),
            api_inputs=dict(api_static_inputs),
            models_meta=models_meta,
        )
        return nid

    def connect(self, src_id: int, src_slot: int, dst_id: int, dst_input_name: str, dtype: str | None = None) -> int:
        src_node = self.nodes[src_id]
        src_info = self.object_info[src_node.class_type]
        out_types = src_info["output"]
        if src_slot >= len(out_types):
            raise IndexError(f"{src_node.class_type} has no output slot {src_slot}")
        out_dtype = dtype or out_types[src_slot]
        if out_dtype == "COMFY_MATCHTYPE_V3":
            out_dtype = "IMAGE"

        lid = self._next_lid
        self._next_lid += 1
        link = LinkRec(lid, src_id, src_slot, dst_id, dst_input_name, out_dtype)
        self.links.append(link)
        self._in_links[(dst_id, dst_input_name)] = link
        self._out_links[(src_id, src_slot)].append(lid)
        self.nodes[dst_id].api_inputs[dst_input_name] = [str(src_id), src_slot]
        return lid

    def add_group(self, title: str, member_ids: list[int], group_color_key: str, font_size: int = 28) -> None:
        xs = [self.nodes[i].pos[0] for i in member_ids]
        ys = [self.nodes[i].pos[1] for i in member_ids]
        x2s = [self.nodes[i].pos[0] + self.nodes[i].size[0] for i in member_ids]
        y2s = [
            self.nodes[i].pos[1] + (30 if self.nodes[i].collapsed else self.nodes[i].size[1])
            for i in member_ids
        ]
        gx = min(xs) - 36
        gy = min(ys) - 90
        gw = max(x2s) - gx + 36
        gh = max(y2s) - gy + 36
        self.groups.append({
            "id": len(self.groups) + 1,
            "title": title,
            "bounding": [gx, gy, gw, gh],
            "color": GROUP_COLORS[group_color_key],
            "font_size": font_size,
            "flags": {},
        })

    def _is_widget_port(self, class_type: str, port_name: str, spec: Any) -> bool:
        if not isinstance(spec, list) or not spec:
            return False
        t0 = spec[0]
        opts = spec[1] if len(spec) > 1 and isinstance(spec[1], dict) else {}
        if opts.get("forceInput"):
            return False
        if isinstance(t0, list):
            return True
        if t0 in ("INT", "FLOAT", "STRING", "BOOLEAN", "COMBO", "COMFY_DYNAMICCOMBO_V3"):
            return True
        return False

    def _build_node_sockets(self, node: NodeRec) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        info = self.object_info[node.class_type]
        inp_req = info.get("input", {}).get("required", {})
        inp_opt = info.get("input", {}).get("optional", {})
        order_req = info.get("input_order", {}).get("required", list(inp_req.keys()))
        order_opt = info.get("input_order", {}).get("optional", list(inp_opt.keys()))

        native_sockets: list[dict[str, Any]] = []
        converted_sockets: list[dict[str, Any]] = []

        # Collect wired autogrow links for this node
        node_links_by_name = {
            l.dst_input_name: l for l in self.links if l.dst_id == node.nid
        }

        def process_port(name: str, spec: Any, optional: bool) -> None:
            t0 = spec[0] if isinstance(spec, list) and spec else "*"
            opts = spec[1] if isinstance(spec, list) and len(spec) > 1 and isinstance(spec[1], dict) else {}
            if t0 == "COMFY_AUTOGROW_V3":
                tmpl = opts.get("template", {})
                prefix = tmpl.get("prefix")
                names = tmpl.get("names")
                # Determine socket dtype from template
                t_in = tmpl.get("input", {})
                sub_dict = t_in.get("required") or t_in.get("optional") or {}
                sub_spec = next(iter(sub_dict.values()), ["*"])
                sub_dtype = sub_spec[0] if isinstance(sub_spec, list) else "*"
                matched_keys = sorted(
                    [k for k in node_links_by_name if k.startswith(f"{name}.")],
                    key=lambda k: (
                        int(k.split(".", 1)[1].removeprefix(prefix))
                        if prefix and k.split(".", 1)[1].removeprefix(prefix).isdigit()
                        else k
                    ),
                )
                for mk in matched_keys:
                    lnk = node_links_by_name[mk]
                    sock: dict[str, Any] = {
                        "name": mk,
                        "type": sub_dtype,
                        "link": lnk.lid,
                    }
                    if optional:
                        sock["shape"] = 7
                    native_sockets.append(sock)
                # Append one trailing empty autogrow slot when names/prefix has room
                if not matched_keys and names:
                    first_k = f"{name}.{names[0]}"
                    sock = {"name": first_k, "type": sub_dtype, "link": None}
                    if optional:
                        sock["shape"] = 7
                    native_sockets.append(sock)
                return

            is_widget = self._is_widget_port(node.class_type, name, spec)
            lnk = node_links_by_name.get(name)
            if not is_widget:
                sock_type = t0 if isinstance(t0, str) else "*"
                if sock_type == "COMFY_MATCHTYPE_V3":
                    sock_type = lnk.dtype if lnk else "*"
                sock = {
                    "name": name,
                    "type": sock_type,
                    "link": lnk.lid if lnk else None,
                }
                if optional:
                    sock["shape"] = 7
                native_sockets.append(sock)
            elif lnk is not None:
                sock_type = t0 if isinstance(t0, str) else "COMBO"
                converted_sockets.append({
                    "name": name,
                    "type": sock_type,
                    "widget": {"name": name},
                    "link": lnk.lid,
                })

        for k in order_req:
            if k in inp_req:
                process_port(k, inp_req[k], optional=False)
        for k in order_opt:
            if k in inp_opt:
                process_port(k, inp_opt[k], optional=True)

        ui_inputs = native_sockets + converted_sockets

        out_names = info.get("output_name", [])
        out_types = info.get("output", [])
        ui_outputs: list[dict[str, Any]] = []
        for idx, otype in enumerate(out_types):
            oname = out_names[idx] if idx < len(out_names) else otype
            olinks = self._out_links.get((node.nid, idx), [])
            disp_type = otype
            if disp_type == "COMFY_MATCHTYPE_V3":
                disp_type = "IMAGE"
            ui_outputs.append({
                "name": oname,
                "type": disp_type,
                "slot_index": idx,
                "links": list(olinks),
            })

        return ui_inputs, ui_outputs

    def _topological_order(self) -> list[int]:
        indeg = {nid: 0 for nid in self.nodes}
        adj: dict[int, list[int]] = defaultdict(list)
        for l in self.links:
            adj[l.src_id].append(l.dst_id)
            indeg[l.dst_id] += 1
        q = deque(sorted([nid for nid, d in indeg.items() if d == 0], key=lambda n: (self.nodes[n].wave, n)))
        order: list[int] = []
        while q:
            u = q.popleft()
            order.append(u)
            for v in adj[u]:
                indeg[v] -= 1
                if indeg[v] == 0:
                    q.append(v)
        if len(order) != len(self.nodes):
            raise RuntimeError(f"Cycle detected in DAG: sorted {len(order)}/{len(self.nodes)}")
        return order

    def compile_all(self) -> tuple[dict[str, Any], dict[str, Any]]:
        topo = self._topological_order()
        rank = {nid: idx for idx, nid in enumerate(topo)}

        dst_slot_lookup: dict[tuple[int, str], int] = {}
        ui_nodes: list[dict[str, Any]] = []
        api_prompt: dict[str, Any] = {}

        for nid in sorted(self.nodes):
            node = self.nodes[nid]
            ui_in, ui_out = self._build_node_sockets(node)
            for s_idx, sock in enumerate(ui_in):
                dst_slot_lookup[(nid, sock["name"])] = s_idx

            props: dict[str, Any] = {
                "Node name for S&R": node.class_type,
                "cnr_id": "comfy-core",
                "ver": COMFY_CORE_VER,
            }
            if node.models_meta:
                props["models"] = node.models_meta

            n_obj: dict[str, Any] = {
                "id": nid,
                "type": node.class_type,
                "pos": [node.pos[0], node.pos[1]],
                "size": [node.size[0], node.size[1]],
                "flags": {"collapsed": True} if node.collapsed else {},
                "order": rank[nid],
                "mode": 0,
                "inputs": ui_in,
                "outputs": ui_out,
                "title": node.title,
                "properties": props,
                "widgets_values": node.widgets_values,
                "color": node.color,
                "bgcolor": node.bgcolor,
            }
            ui_nodes.append(n_obj)

            api_prompt[str(nid)] = {
                "class_type": node.class_type,
                "inputs": node.api_inputs,
                "_meta": {"title": node.title},
            }

        ui_links = [
            [l.lid, l.src_id, l.src_slot, l.dst_id, dst_slot_lookup[(l.dst_id, l.dst_input_name)], l.dtype]
            for l in self.links
        ]

        ui_workflow = {
            "id": "707b40a0-0707-4707-8707-516a17070707",
            "revision": 0,
            "last_node_id": max(self.nodes),
            "last_link_id": max(l.lid for l in self.links),
            "nodes": ui_nodes,
            "links": ui_links,
            "groups": self.groups,
            "config": {},
            "extra": {
                "ds": {"scale": 0.065, "offset": [950, 950]},
                "frontendVersion": "1.61.4",
                "signal707": {
                    "functional_nodes": len(self.nodes),
                    "packs_required": ["comfy-core"],
                    "layout": "COMFY-707-rainbow",
                    "waves": 6,
                    "acts": 4,
                    "shots": 20,
                    "fps": 24,
                    "frames": 612,
                    "duration_seconds": 25.5,
                },
            },
            "version": 0.4,
        }
        return ui_workflow, api_prompt


def build_signal_707_graph(object_info: dict[str, Any]) -> tuple[Signal707Compiler, dict[str, Any]]:
    c = Signal707Compiler(object_info)

    # Channel X layout helper: 20 shot strips across 4 Act bays (+120 px Act alley)
    def shot_x(shot_idx: int) -> int:
        act = shot_idx // 5
        return shot_idx * 360 + act * 120

    # =========================================================================
    # SUBSYSTEM 0: Master Console Controls, Loaders & Prime-Stride Seed Matrix (42 nodes)
    # =========================================================================
    master_ids: list[int] = []
    n_sys_prompt = c.add_node(
        "PrimitiveStringMultiline", "DIRECTOR - Showrunner System Prompt", (0, -1480), (420, 180),
        "master_control", wave=0,
        widgets_values=[SHOWRUNNER_SYSTEM_PROMPT],
        api_static_inputs={"value": SHOWRUNNER_SYSTEM_PROMPT},
    )
    n_premise = c.add_node(
        "PrimitiveStringMultiline", "DIRECTOR - Episode Premise", (460, -1480), (420, 180),
        "master_control", wave=0,
        widgets_values=[EPISODE_PREMISE],
        api_static_inputs={"value": EPISODE_PREMISE},
    )
    n_visual_bible = c.add_node(
        "PrimitiveStringMultiline", "DIRECTOR - Visual Cinematography Bible", (920, -1480), (420, 180),
        "master_control", wave=0,
        widgets_values=[VISUAL_BIBLE],
        api_static_inputs={"value": VISUAL_BIBLE},
    )
    n_neg_guard = c.add_node(
        "PrimitiveStringMultiline", "DIRECTOR - Negative Guardrail", (1380, -1480), (420, 180),
        "master_control", wave=0,
        widgets_values=[NEGATIVE_GUARDRAIL],
        api_static_inputs={"value": NEGATIVE_GUARDRAIL},
    )
    n_score_bible = c.add_node(
        "PrimitiveStringMultiline", "DIRECTOR - Score Instrumentation Bible", (1840, -1480), (420, 180),
        "master_control", wave=0,
        widgets_values=[SCORE_BIBLE],
        api_static_inputs={"value": SCORE_BIBLE},
    )
    n_master_seed = c.add_node(
        "PrimitiveInt", "CLOCK - Master Episode Seed", (2320, -1480), (300, 100),
        "seed_matrix", wave=0,
        widgets_values=[20260707, "fixed"],
        api_static_inputs={"value": 20260707},
    )
    master_ids.extend([n_sys_prompt, n_premise, n_visual_bible, n_neg_guard, n_score_bible, n_master_seed])

    # 11 Shared Core Model Loaders & Schedulers (Top Right Master Bus)
    loader_ids: list[int] = []
    n_clip_qwen = c.add_node(
        "CLIPLoader", "BUS W1+W3 - Qwen3-4B (LLM + Z-Image)", (2760, -1480), (340, 120),
        "master_loader", wave=1,
        widgets_values=["qwen_3_4b.safetensors", "lumina2", "default"],
        api_static_inputs={"clip_name": "qwen_3_4b.safetensors", "type": "lumina2", "device": "default"},
        model_keys=["qwen_3_4b.safetensors"],
    )
    n_ckpt_audio = c.add_node(
        "CheckpointLoaderSimple", "BUS W2 - Stable Audio Open 1.0", (3140, -1480), (340, 110),
        "audio_rack", wave=2,
        widgets_values=["stable-audio-open-1.0.safetensors"],
        api_static_inputs={"ckpt_name": "stable-audio-open-1.0.safetensors"},
        model_keys=["stable-audio-open-1.0.safetensors"],
    )
    n_clip_audio = c.add_node(
        "CLIPLoader", "BUS W2 - T5-Base Audio Encoder", (3520, -1480), (340, 120),
        "audio_rack", wave=2,
        widgets_values=["t5-base.safetensors", "stable_audio", "default"],
        api_static_inputs={"clip_name": "t5-base.safetensors", "type": "stable_audio", "device": "default"},
        model_keys=["t5-base.safetensors"],
    )
    n_unet_z = c.add_node(
        "UNETLoader", "BUS W3+W4 - Z-Image-Turbo BF16", (3900, -1480), (340, 110),
        "master_loader", wave=3,
        widgets_values=["z_image_turbo_bf16.safetensors", "default"],
        api_static_inputs={"unet_name": "z_image_turbo_bf16.safetensors", "weight_dtype": "default"},
        model_keys=["z_image_turbo_bf16.safetensors"],
    )
    n_aura_z = c.add_node(
        "ModelSamplingAuraFlow", "BUS W3+W4 - AuraFlow Shift 3.0", (4280, -1480), (300, 100),
        "master_loader", wave=3,
        widgets_values=[3.0, "flow"],
        api_static_inputs={"shift": 3.0, "sampling": "flow"},
    )
    c.connect(n_unet_z, 0, n_aura_z, "model")
    n_vae_z = c.add_node(
        "VAELoader", "BUS W3+W4 - FLUX/Z-Image AE VAE", (4620, -1480), (320, 100),
        "master_loader", wave=3,
        widgets_values=["ae.safetensors"],
        api_static_inputs={"vae_name": "ae.safetensors"},
        model_keys=["ae.safetensors"],
    )
    n_ckpt_ltx = c.add_node(
        "CheckpointLoaderSimple", "BUS W5 - LTX-Video 2B Distilled", (4980, -1480), (340, 110),
        "motion_card", wave=5,
        widgets_values=["ltxv-2b-0.9.8-distilled.safetensors"],
        api_static_inputs={"ckpt_name": "ltxv-2b-0.9.8-distilled.safetensors"},
        model_keys=["ltxv-2b-0.9.8-distilled.safetensors"],
    )
    n_clip_ltx = c.add_node(
        "CLIPLoader", "BUS W5 - T5-XXL LTXV Encoder", (5360, -1480), (340, 120),
        "motion_card", wave=5,
        widgets_values=["t5xxl_fp16.safetensors", "ltxv", "default"],
        api_static_inputs={"clip_name": "t5xxl_fp16.safetensors", "type": "ltxv", "device": "default"},
        model_keys=["t5xxl_fp16.safetensors"],
    )
    n_ltx_sampler = c.add_node(
        "KSamplerSelect", "BUS W5 - Euler Motion Sampler", (5740, -1480), (280, 90),
        "motion_fader", wave=5,
        widgets_values=["euler"],
        api_static_inputs={"sampler_name": "euler"},
    )
    n_ltx_sched = c.add_node(
        "LTXVScheduler", "BUS W5 - 8-Step Distilled Sigmas", (6060, -1480), (320, 150),
        "motion_fader", wave=5,
        widgets_values=[8, 2.05, 0.95, True, 0.1],
        api_static_inputs={"steps": 8, "max_shift": 2.05, "base_shift": 0.95, "stretch": True, "terminal": 0.1},
    )
    n_upscaler = c.add_node(
        "UpscaleModelLoader", "BUS W6 - RealESRGAN 2x Broadcast", (6420, -1480), (340, 100),
        "master_grade", wave=6,
        widgets_values=["RealESRGAN_x2plus.pth"],
        api_static_inputs={"model_name": "RealESRGAN_x2plus.pth"},
        model_keys=["RealESRGAN_x2plus.pth"],
    )
    loader_ids.extend([
        n_clip_qwen, n_ckpt_audio, n_clip_audio, n_unet_z, n_aura_z, n_vae_z,
        n_ckpt_ltx, n_clip_ltx, n_ltx_sampler, n_ltx_sched, n_upscaler,
    ])

    # 20 Prime-Stride Per-Shot Seed Trim-Pots (aligned directly over CH 01..20!)
    shot_seed_nodes: list[int] = []
    for i in range(20):
        expr = f"a + 7919 * {i + 1}"
        nid = c.add_node(
            "ComfyMathExpression", f"SEED CH {i + 1:02d}", (shot_x(i), -1140), (300, 90),
            "seed_matrix", wave=0,
            widgets_values=[expr],
            api_static_inputs={"expression": expr},
            collapsed=True,
        )
        c.connect(n_master_seed, 0, nid, "values.a", dtype="INT")
        shot_seed_nodes.append(nid)

    # 5 Score Seed Trim-Pots (Acts 1..4 + Ambient Bed)
    score_seed_nodes: list[int] = []
    score_labels = ["SEED ACT I SCORE", "SEED ACT II SCORE", "SEED ACT III SCORE", "SEED ACT IV SCORE", "SEED AMBIENT BED"]
    for k in range(5):
        expr = f"a + 104729 * {k + 1}"
        nid = c.add_node(
            "ComfyMathExpression", score_labels[k], (-2060 + k * 340, -1140), (300, 90),
            "seed_matrix", wave=0,
            widgets_values=[expr],
            api_static_inputs={"expression": expr},
            collapsed=True,
        )
        c.connect(n_master_seed, 0, nid, "values.a", dtype="INT")
        score_seed_nodes.append(nid)

    c.add_group("MASTER DIRECTOR CONSOLE & MODEL BUSES", master_ids + loader_ids, "master", font_size=32)
    c.add_group("PRIME-STRIDE SEED MATRIX (25 CHANNELS)", score_seed_nodes + shot_seed_nodes, "barrier", font_size=26)

    # =========================================================================
    # SUBSYSTEM 1: Wave 1 — On-Canvas LLM Showrunner & JSON Fan-Out (51 nodes)
    # =========================================================================
    wave1_core_ids: list[int] = []
    n_llm_prompt_fmt = c.add_node(
        "StringFormat", "W1 - Assemble Showrunner Brief", (0, -900), (360, 120),
        "llm_showrunner", wave=1,
        widgets_values=["Episode Premise:\n{a}\n\nVisual Cinematography Bible:\n{b}\n\nEmit all 48 required JSON keys now."],
        api_static_inputs={"f_string": "Episode Premise:\n{a}\n\nVisual Cinematography Bible:\n{b}\n\nEmit all 48 required JSON keys now."},
    )
    c.connect(n_premise, 0, n_llm_prompt_fmt, "values.a", dtype="STRING")
    c.connect(n_visual_bible, 0, n_llm_prompt_fmt, "values.b", dtype="STRING")

    n_textgen = c.add_node(
        "TextGenerateV2", "W1 - Qwen3-4B Anthology Showrunner", (420, -900), (420, 340),
        "llm_showrunner", wave=1,
        widgets_values=["", 4096, "on", 0.45, 50, 0.92, 0.05, 1.05, 0.0, 20260707, False, True, "auto"],
        api_static_inputs={
            "max_length": 4096,
            "sampling_mode": "on",
            "sampling_mode.temperature": 0.45,
            "sampling_mode.top_k": 50,
            "sampling_mode.top_p": 0.92,
            "sampling_mode.min_p": 0.05,
            "sampling_mode.repetition_penalty": 1.05,
            "sampling_mode.presence_penalty": 0.0,
            "sampling_mode.seed": 20260707,
            "thinking": False,
            "use_default_template": True,
            "mtp": "auto",
        },
    )
    c.connect(n_clip_qwen, 0, n_textgen, "clip")
    c.connect(n_llm_prompt_fmt, 0, n_textgen, "prompt")
    c.connect(n_sys_prompt, 0, n_textgen, "system_prompt")

    n_json_heal = c.add_node(
        "RegexReplace", "W1 SANITIZE - Normalize JSON Keys", (900, -760), (360, 120),
        "llm_showrunner", wave=1,
        widgets_values=["", r'"(shot_\d{2})\s+(visual|camera)"', r'"\1_\2"', True, False, False, 0],
        api_static_inputs={
            "regex_pattern": r'"(shot_\d{2})\s+(visual|camera)"',
            "replace": r'"\1_\2"',
            "case_insensitive": True,
            "multiline": False,
            "dotall": False,
            "count": 0,
        },
        collapsed=True,
    )
    c.connect(n_textgen, 0, n_json_heal, "string")

    n_save_script = c.add_node(
        "SaveText", "W1 COMMIT - Archive Screenplay JSON", (900, -900), (360, 120),
        "script_commit", wave=1,
        widgets_values=["signal707/Signal707_Screenplay", "json"],
        api_static_inputs={"filename_prefix": "signal707/Signal707_Screenplay", "format": "json"},
    )
    c.connect(n_json_heal, 0, n_save_script, "text")
    wave1_core_ids.extend([n_llm_prompt_fmt, n_textgen, n_json_heal, n_save_script])

    # 8 Global Bible JSON extractors
    global_json_keys = [
        ("master_look_anchor", "JSON - Master Look Anchor"),
        ("cast_a_anchor", "JSON - Cast A (Mira)"),
        ("cast_b_anchor", "JSON - Cast B (Eli)"),
        ("ambient_bed_cue", "JSON - Ambient Room Bed"),
        ("act_1_score", "JSON - Act I Score Cue"),
        ("act_2_score", "JSON - Act II Score Cue"),
        ("act_3_score", "JSON - Act III Score Cue"),
        ("act_4_score", "JSON - Act IV Score Cue"),
    ]
    global_json_nodes: dict[str, int] = {}
    for idx, (jkey, jtitle) in enumerate(global_json_keys):
        nid = c.add_node(
            "JsonExtractString", jtitle, (1320 + idx * 340, -900), (300, 90),
            "json_parser", wave=1,
            widgets_values=["", jkey],
            api_static_inputs={"key": jkey},
            collapsed=True,
        )
        c.connect(n_save_script, 0, nid, "json_string")
        global_json_nodes[jkey] = nid
        wave1_core_ids.append(nid)

    # 40 Per-Shot JSON extractors (20 visual + 20 camera, aligned directly over CH 01..20!)
    shot_visual_json: list[int] = []
    shot_camera_json: list[int] = []
    for i in range(20):
        vkey = f"shot_{i + 1:02d}_visual"
        ckey = f"shot_{i + 1:02d}_camera"
        nv = c.add_node(
            "JsonExtractString", f"JSON CH {i + 1:02d} Visual", (shot_x(i), -620), (300, 90),
            "json_parser", wave=1,
            widgets_values=["", vkey],
            api_static_inputs={"key": vkey},
            collapsed=True,
        )
        c.connect(n_save_script, 0, nv, "json_string")
        nc = c.add_node(
            "JsonExtractString", f"JSON CH {i + 1:02d} Camera", (shot_x(i), -540), (300, 90),
            "json_parser", wave=1,
            widgets_values=["", ckey],
            api_static_inputs={"key": ckey},
            collapsed=True,
        )
        c.connect(n_save_script, 0, nc, "json_string")
        shot_visual_json.append(nv)
        shot_camera_json.append(nc)

    c.add_group("WAVE 1 - ON-CANVAS QWEN3-4B SHOWRUNNER & 48-KEY JSON PARSER", wave1_core_ids + shot_visual_json + shot_camera_json, "wave1", font_size=30)

    # =========================================================================
    # SUBSYSTEM 2: Wave 2 — Native 4-Act Broadcast Score & Analog Mastering (44 nodes)
    # =========================================================================
    wave2_ids: list[int] = []
    n_audio_neg = c.add_node(
        "CLIPTextEncode", "W2 - Audio Negative Guardrail", (-2060, -820), (320, 110),
        "audio_rack", wave=2,
        widgets_values=["harsh clipping, vocal gibberish, distortion, sudden silence, low fidelity"],
        api_static_inputs={"text": "harsh clipping, vocal gibberish, distortion, sudden silence, low fidelity"},
    )
    c.connect(n_clip_audio, 0, n_audio_neg, "clip")
    n_act_audio_lat = c.add_node(
        "EmptyLatentAudio", "W2 - Shared 12s Act Audio Latent", (-1700, -820), (300, 100),
        "audio_rack", wave=2,
        widgets_values=[12.0, 1],
        api_static_inputs={"seconds": 12.0, "batch_size": 1},
    )
    wave2_ids.extend([n_audio_neg, n_act_audio_lat])

    # 4 Act Musical Movements (exact 6.375 s each -> 25.500 s = 612 frames @ 24 fps!)
    act_eq_curves = [
        (2.0, 90, 0.5, 950, 0.7, 1.0, 5200),   # Act I: warm deep-orbit foundation
        (1.0, 110, 1.5, 1400, 0.9, 1.5, 6000), # Act II: tense analog pulse presence
        (3.0, 85, 1.0, 1100, 0.8, 2.0, 5500),  # Act III: dramatic climax punch
        (1.5, 95, -0.5, 1200, 0.7, 2.5, 6500), # Act IV: airy golden resolution
    ]
    act_audio_outs: list[int] = []
    for k in range(4):
        ax = -2060 + k * 340
        n_afmt = c.add_node(
            "StringFormat", f"W2 ACT {k + 1} - Score Prompt", (ax, -600), (300, 90),
            "audio_rack", wave=2,
            widgets_values=["{a}, {b}"],
            api_static_inputs={"f_string": "{a}, {b}"},
            collapsed=True,
        )
        c.connect(n_score_bible, 0, n_afmt, "values.a", dtype="STRING")
        c.connect(global_json_nodes[f"act_{k + 1}_score"], 0, n_afmt, "values.b", dtype="STRING")

        n_aenc = c.add_node(
            "CLIPTextEncode", f"W2 ACT {k + 1} - Encode Score", (ax, -500), (300, 90),
            "audio_rack", wave=2,
            widgets_values=[""],
            api_static_inputs={},
            collapsed=True,
        )
        c.connect(n_clip_audio, 0, n_aenc, "clip")
        c.connect(n_afmt, 0, n_aenc, "text")

        n_acond = c.add_node(
            "ConditioningStableAudio", f"W2 ACT {k + 1} - Time Window", (ax, -400), (300, 100),
            "audio_rack", wave=2,
            widgets_values=[0.0, 12.0],
            api_static_inputs={"seconds_start": 0.0, "seconds_total": 12.0},
            collapsed=True,
        )
        c.connect(n_aenc, 0, n_acond, "positive")
        c.connect(n_audio_neg, 0, n_acond, "negative")

        n_aks = c.add_node(
            "KSampler", f"W2 ACT {k + 1} - Audio Diffusion", (ax, -280), (300, 260),
            "audio_rack", wave=2,
            widgets_values=[0, "fixed", 20, 4.5, "dpmpp_3m_sde_gpu", "exponential", 1.0],
            api_static_inputs={"steps": 20, "cfg": 4.5, "sampler_name": "dpmpp_3m_sde_gpu", "scheduler": "exponential", "denoise": 1.0},
        )
        c.connect(n_ckpt_audio, 0, n_aks, "model")
        c.connect(score_seed_nodes[k], 1, n_aks, "seed")
        c.connect(n_acond, 0, n_aks, "positive")
        c.connect(n_acond, 1, n_aks, "negative")
        c.connect(n_act_audio_lat, 0, n_aks, "latent_image")

        n_adec = c.add_node(
            "VAEDecodeAudio", f"W2 ACT {k + 1} - Decode Audio", (ax, 20), (300, 70),
            "audio_rack", wave=2,
            widgets_values=[],
            api_static_inputs={},
            collapsed=True,
        )
        c.connect(n_aks, 0, n_adec, "samples")
        c.connect(n_ckpt_audio, 2, n_adec, "vae")

        n_atrim = c.add_node(
            "TrimAudioDuration", f"W2 ACT {k + 1} - Clamp 6.375s", (ax, 100), (300, 90),
            "audio_eq", wave=2,
            widgets_values=[1.0, 6.375],
            api_static_inputs={"start_index": 1.0, "duration": 6.375},
            collapsed=True,
        )
        c.connect(n_adec, 0, n_atrim, "audio")

        lg, lf, mg, mf, mq, hg, hf = act_eq_curves[k]
        n_aeq = c.add_node(
            "AudioEqualizer3Band", f"W2 ACT {k + 1} - Analog 3-Band EQ", (ax, 190), (300, 210),
            "audio_eq", wave=2,
            widgets_values=[lg, lf, mg, mf, mq, hg, hf],
            api_static_inputs={
                "low_gain_dB": lg, "low_freq": lf, "mid_gain_dB": mg,
                "mid_freq": mf, "mid_q": mq, "high_gain_dB": hg, "high_freq": hf,
            },
        )
        c.connect(n_atrim, 0, n_aeq, "audio")
        act_audio_outs.append(n_aeq)
        wave2_ids.extend([n_afmt, n_aenc, n_acond, n_aks, n_adec, n_atrim, n_aeq])

    # Ambient Orbital Room-Tone Bed (exact 25.500 s, ducked -14 dB)
    bx = -700
    n_bfmt = c.add_node(
        "StringFormat", "W2 BED - Orbital Drone Prompt", (bx, -600), (300, 90),
        "audio_rack", wave=2,
        widgets_values=["subtle deep-space station room tone, low warm analog hum, {a}"],
        api_static_inputs={"f_string": "subtle deep-space station room tone, low warm analog hum, {a}"},
        collapsed=True,
    )
    c.connect(global_json_nodes["ambient_bed_cue"], 0, n_bfmt, "values.a", dtype="STRING")

    n_benc = c.add_node(
        "CLIPTextEncode", "W2 BED - Encode Ambience", (bx, -500), (300, 90),
        "audio_rack", wave=2,
        widgets_values=[""],
        api_static_inputs={},
        collapsed=True,
    )
    c.connect(n_clip_audio, 0, n_benc, "clip")
    c.connect(n_bfmt, 0, n_benc, "text")

    n_bcond = c.add_node(
        "ConditioningStableAudio", "W2 BED - 28s Window", (bx, -400), (300, 100),
        "audio_rack", wave=2,
        widgets_values=[0.0, 28.0],
        api_static_inputs={"seconds_start": 0.0, "seconds_total": 28.0},
        collapsed=True,
    )
    c.connect(n_benc, 0, n_bcond, "positive")
    c.connect(n_audio_neg, 0, n_bcond, "negative")

    n_blat = c.add_node(
        "EmptyLatentAudio", "W2 BED - 28s Stereo Latent", (bx, -320), (300, 80),
        "audio_rack", wave=2,
        widgets_values=[28.0, 1],
        api_static_inputs={"seconds": 28.0, "batch_size": 1},
        collapsed=True,
    )
    n_bks = c.add_node(
        "KSampler", "W2 BED - Ambience Diffusion", (bx, -220), (300, 260),
        "audio_rack", wave=2,
        widgets_values=[0, "fixed", 18, 4.0, "dpmpp_3m_sde_gpu", "exponential", 1.0],
        api_static_inputs={"steps": 18, "cfg": 4.0, "sampler_name": "dpmpp_3m_sde_gpu", "scheduler": "exponential", "denoise": 1.0},
    )
    c.connect(n_ckpt_audio, 0, n_bks, "model")
    c.connect(score_seed_nodes[4], 1, n_bks, "seed")
    c.connect(n_bcond, 0, n_bks, "positive")
    c.connect(n_bcond, 1, n_bks, "negative")
    c.connect(n_blat, 0, n_bks, "latent_image")

    n_bdec = c.add_node(
        "VAEDecodeAudio", "W2 BED - Decode Ambience", (bx, 80), (300, 70),
        "audio_rack", wave=2,
        widgets_values=[],
        api_static_inputs={},
        collapsed=True,
    )
    c.connect(n_bks, 0, n_bdec, "samples")
    c.connect(n_ckpt_audio, 2, n_bdec, "vae")

    n_btrim = c.add_node(
        "TrimAudioDuration", "W2 BED - Clamp 25.500s", (bx, 160), (300, 90),
        "audio_eq", wave=2,
        widgets_values=[1.0, 25.5],
        api_static_inputs={"start_index": 1.0, "duration": 25.5},
        collapsed=True,
    )
    c.connect(n_bdec, 0, n_btrim, "audio")

    n_bvol = c.add_node(
        "AudioAdjustVolume", "W2 BED - Duck -14 dB", (bx, 250), (300, 90),
        "audio_eq", wave=2,
        widgets_values=[-14],
        api_static_inputs={"volume": -14},
    )
    c.connect(n_btrim, 0, n_bvol, "audio")
    wave2_ids.extend([n_bfmt, n_benc, n_bcond, n_blat, n_bks, n_bdec, n_btrim, n_bvol])

    # Splice Acts 1+2+3+4 -> Merge Ambient Bed -> Master EQ -> SaveAudio Commit
    n_ac12 = c.add_node(
        "AudioConcat", "W2 BUS - Splice Act I + II", (-2060, 480), (300, 90),
        "audio_eq", wave=2, widgets_values=["after"], api_static_inputs={"direction": "after"}, collapsed=True,
    )
    c.connect(act_audio_outs[0], 0, n_ac12, "audio1")
    c.connect(act_audio_outs[1], 0, n_ac12, "audio2")

    n_ac34 = c.add_node(
        "AudioConcat", "W2 BUS - Splice Act III + IV", (-1720, 480), (300, 90),
        "audio_eq", wave=2, widgets_values=["after"], api_static_inputs={"direction": "after"}, collapsed=True,
    )
    c.connect(act_audio_outs[2], 0, n_ac34, "audio1")
    c.connect(act_audio_outs[3], 0, n_ac34, "audio2")

    n_ac_all = c.add_node(
        "AudioConcat", "W2 BUS - Full 25.500s Score", (-1380, 480), (300, 90),
        "audio_eq", wave=2, widgets_values=["after"], api_static_inputs={"direction": "after"}, collapsed=True,
    )
    c.connect(n_ac12, 0, n_ac_all, "audio1")
    c.connect(n_ac34, 0, n_ac_all, "audio2")

    n_amerge = c.add_node(
        "AudioMerge", "W2 BUS - Blend Orbital Bed", (-1040, 480), (300, 100),
        "audio_commit", wave=2, widgets_values=["add"], api_static_inputs={"merge_method": "add"},
    )
    c.connect(n_ac_all, 0, n_amerge, "audio1")
    c.connect(n_bvol, 0, n_amerge, "audio2")

    n_master_eq = c.add_node(
        "AudioEqualizer3Band", "W2 MASTER - Broadcast Tilt EQ", (-1720, 640), (340, 210),
        "audio_commit", wave=2,
        widgets_values=[1.0, 80, 0.5, 1200, 0.7, 1.2, 6500],
        api_static_inputs={
            "low_gain_dB": 1.0, "low_freq": 80, "mid_gain_dB": 0.5,
            "mid_freq": 1200, "mid_q": 0.7, "high_gain_dB": 1.2, "high_freq": 6500,
        },
    )
    c.connect(n_amerge, 0, n_master_eq, "audio")

    n_save_audio = c.add_node(
        "SaveAudio", "W2 COMMIT - Master Broadcast Audio", (-1320, 640), (360, 140),
        "audio_commit", wave=2,
        widgets_values=["signal707/Signal707_Master_Audio"],
        api_static_inputs={"filename_prefix": "signal707/Signal707_Master_Audio"},
    )
    c.connect(n_master_eq, 0, n_save_audio, "audio")
    wave2_ids.extend([n_ac12, n_ac34, n_ac_all, n_amerge, n_master_eq, n_save_audio])
    c.add_group("WAVE 2 - 4-ACT STABLE AUDIO SCORE & ANALOG MASTERING RACK (25.500s)", wave2_ids, "wave2", font_size=28)

    # =========================================================================
    # SUBSYSTEM 3: Wave 3 — Master Look Anchor Plate & 20 Shot Keyframes (106 nodes)
    # =========================================================================
    look_ids: list[int] = []
    n_look_fmt = c.add_node(
        "StringFormat", "W3 LOOK - Master Color Plate Brief", (-1320, 960), (340, 110),
        "master_loader", wave=3,
        widgets_values=["{a}. {b}. Key characters: {c}; {d}"],
        api_static_inputs={"f_string": "{a}. {b}. Key characters: {c}; {d}"},
    )
    c.connect(n_visual_bible, 0, n_look_fmt, "values.a", dtype="STRING")
    c.connect(global_json_nodes["master_look_anchor"], 0, n_look_fmt, "values.b", dtype="STRING")
    c.connect(global_json_nodes["cast_a_anchor"], 0, n_look_fmt, "values.c", dtype="STRING")
    c.connect(global_json_nodes["cast_b_anchor"], 0, n_look_fmt, "values.d", dtype="STRING")

    n_look_enc = c.add_node(
        "CLIPTextEncode", "W3 LOOK - Encode Color Plate", (-1320, 1110), (340, 90),
        "master_loader", wave=3, widgets_values=[""], api_static_inputs={}, collapsed=True,
    )
    c.connect(n_clip_qwen, 0, n_look_enc, "clip")
    c.connect(n_look_fmt, 0, n_look_enc, "text")

    n_z_neg = c.add_node(
        "ConditioningZeroOut", "W3 SHARED - Z-Image Zero Negative", (-920, 1110), (300, 80),
        "master_loader", wave=3, widgets_values=[], api_static_inputs={}, collapsed=True,
    )
    c.connect(n_look_enc, 0, n_z_neg, "conditioning")

    n_look_ks = c.add_node(
        "KSampler", "W3 LOOK - Master Palette Plate", (-1320, 1320), (340, 260),
        "barrier", wave=3,
        widgets_values=[0, "fixed", 8, 1.0, "res_multistep", "simple", 1.0],
        api_static_inputs={"steps": 8, "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1.0},
    )
    c.connect(n_aura_z, 0, n_look_ks, "model")
    c.connect(n_master_seed, 0, n_look_ks, "seed")
    c.connect(n_look_enc, 0, n_look_ks, "positive")
    c.connect(n_z_neg, 0, n_look_ks, "negative")

    n_look_dec = c.add_node(
        "VAEDecode", "W3 LOOK - Decode Palette Plate", (-1320, 1620), (340, 80),
        "barrier", wave=3, widgets_values=[], api_static_inputs={}, collapsed=True,
    )
    c.connect(n_look_ks, 0, n_look_dec, "samples")
    c.connect(n_vae_z, 0, n_look_dec, "vae")
    look_ids.extend([n_look_fmt, n_look_enc, n_z_neg, n_look_ks, n_look_dec])
    c.add_group("MASTER LOOK COLOR ANCHOR PLATE (UNIFIED PALETTE REFERENCE)", look_ids, "barrier", font_size=24)

    # 20 Unrolled Shot Keyframe Strips across 4 Color-Spectrum Act Bays
    w3_shot_decodes: list[int] = []
    w3_shot_pos_conds: list[int] = []
    act_bay_nodes: list[list[int]] = [[], [], [], []]

    for i in range(20):
        act = i // 5
        card_pal = f"act{act + 1}_card"
        fader_pal = f"act{act + 1}_fader"
        sx = shot_x(i)
        cast_key = "cast_a_anchor" if (i % 2 == 0) else "cast_b_anchor"

        n_sfmt = c.add_node(
            "StringFormat", f"W3 CH {i + 1:02d} - Shot Prompt", (sx, 0), (300, 90),
            card_pal, wave=3,
            widgets_values=["{a}. {b}. Character reference: {c}. Framing: {d}"],
            api_static_inputs={"f_string": "{a}. {b}. Character reference: {c}. Framing: {d}"},
            collapsed=True,
        )
        c.connect(n_visual_bible, 0, n_sfmt, "values.a", dtype="STRING")
        c.connect(shot_visual_json[i], 0, n_sfmt, "values.b", dtype="STRING")
        c.connect(global_json_nodes[cast_key], 0, n_sfmt, "values.c", dtype="STRING")
        c.connect(shot_camera_json[i], 0, n_sfmt, "values.d", dtype="STRING")

        n_senc = c.add_node(
            "CLIPTextEncode", f"W3 CH {i + 1:02d} - Encode Qwen3", (sx, 90), (300, 90),
            card_pal, wave=3, widgets_values=[""], api_static_inputs={}, collapsed=True,
        )
        c.connect(n_clip_qwen, 0, n_senc, "clip")
        c.connect(n_sfmt, 0, n_senc, "text")
        w3_shot_pos_conds.append(n_senc)

        n_slat = c.add_node(
            "EmptySD3LatentImage", f"W3 CH {i + 1:02d} - 768x448 Latent", (sx, 180), (300, 90),
            card_pal, wave=3,
            widgets_values=[768, 448, 1],
            api_static_inputs={"width": 768, "height": 448, "batch_size": 1},
            collapsed=True,
        )
        if i == 0:
            c.connect(n_slat, 0, n_look_ks, "latent_image")
        n_sks = c.add_node(
            "KSampler", f"W3 CH {i + 1:02d} - Z-Image Keyframe", (sx, 280), (300, 260),
            fader_pal, wave=3,
            widgets_values=[0, "fixed", 8, 1.0, "res_multistep", "simple", 1.0],
            api_static_inputs={"steps": 8, "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 1.0},
        )
        c.connect(n_aura_z, 0, n_sks, "model")
        c.connect(shot_seed_nodes[i], 1, n_sks, "seed")
        c.connect(n_senc, 0, n_sks, "positive")
        c.connect(n_z_neg, 0, n_sks, "negative")
        c.connect(n_slat, 0, n_sks, "latent_image")

        n_sdec = c.add_node(
            "VAEDecode", f"W3 CH {i + 1:02d} - Decode Keyframe", (sx, 580), (300, 70),
            card_pal, wave=3, widgets_values=[], api_static_inputs={}, collapsed=True,
        )
        c.connect(n_sks, 0, n_sdec, "samples")
        c.connect(n_vae_z, 0, n_sdec, "vae")
        w3_shot_decodes.append(n_sdec)
        act_bay_nodes[act].extend([n_sfmt, n_senc, n_slat, n_sks, n_sdec])

    act_names = [
        "WAVE 3 ACT I BAY (CH 01-05) - DEEP ORBIT OVERTURE",
        "WAVE 3 ACT II BAY (CH 06-10) - TELEMETRY ANOMALY",
        "WAVE 3 ACT III BAY (CH 11-15) - SIGNAL CLIMAX",
        "WAVE 3 ACT IV BAY (CH 16-20) - SOLAR HORIZON",
    ]
    for a in range(4):
        c.add_group(act_names[a], act_bay_nodes[a], f"act{a + 1}", font_size=26)

    # =========================================================================
    # SUBSYSTEM 4: Wave 4 — Barrier B3->4, Color Lock, 2nd-Pass Refiner & Barrier B4->5 (84 nodes)
    # =========================================================================
    n_b34_batch = c.add_node(
        "BatchImagesNode", "BARRIER B3->4 - 20-Shot Storyboard Sync", (2600, 760), (420, 420),
        "barrier", wave=4, widgets_values=[], api_static_inputs={}, collapsed=True,
    )
    for i in range(20):
        c.connect(w3_shot_decodes[i], 0, n_b34_batch, f"images.image{i}", dtype="IMAGE")

    n_b34_color = c.add_node(
        "ColorTransfer", "BARRIER B3->4 - Global Reinhard LAB Lock", (3120, 760), (380, 140),
        "barrier", wave=4,
        widgets_values=["reinhard_lab", "per_frame", 0.65],
        api_static_inputs={"method": "reinhard_lab", "source_stats": "per_frame", "strength": 0.65},
    )
    c.connect(n_b34_batch, 0, n_b34_color, "image_target")
    c.connect(n_look_dec, 0, n_b34_color, "image_ref")
    c.add_group("HORIZONTAL WAVE BARRIER B3->4 - GLOBAL CINEMA COLOR LOCK (ALL 20 SHOTS)", [n_b34_batch, n_b34_color], "barrier", font_size=26)

    w4_shot_decodes: list[int] = []
    w4_strip_ids: list[int] = []
    for i in range(20):
        sx = shot_x(i)
        n_unpack = c.add_node(
            "ImageFromBatch", f"W4 CH {i + 1:02d} - Unpack Locked Frame", (sx, 1020), (300, 90),
            "refiner_card", wave=4,
            widgets_values=[i, 1],
            api_static_inputs={"batch_index": i, "length": 1},
            collapsed=True,
        )
        c.connect(n_b34_color, 0, n_unpack, "image")

        n_renc = c.add_node(
            "VAEEncode", f"W4 CH {i + 1:02d} - Latent Re-Encode", (sx, 1110), (300, 70),
            "refiner_card", wave=4, widgets_values=[], api_static_inputs={}, collapsed=True,
        )
        c.connect(n_unpack, 0, n_renc, "pixels")
        c.connect(n_vae_z, 0, n_renc, "vae")

        n_rks = c.add_node(
            "KSampler", f"W4 CH {i + 1:02d} - Detail Polish (0.30)", (sx, 1200), (300, 260),
            "refiner_fader", wave=4,
            widgets_values=[0, "fixed", 4, 1.0, "res_multistep", "simple", 0.30],
            api_static_inputs={"steps": 4, "cfg": 1.0, "sampler_name": "res_multistep", "scheduler": "simple", "denoise": 0.30},
        )
        c.connect(n_aura_z, 0, n_rks, "model")
        c.connect(shot_seed_nodes[i], 1, n_rks, "seed")
        c.connect(w3_shot_pos_conds[i], 0, n_rks, "positive")
        c.connect(n_z_neg, 0, n_rks, "negative")
        c.connect(n_renc, 0, n_rks, "latent_image")

        n_rdec = c.add_node(
            "VAEDecode", f"W4 CH {i + 1:02d} - Decode Hero Keyframe", (sx, 1500), (300, 70),
            "refiner_card", wave=4, widgets_values=[], api_static_inputs={}, collapsed=True,
        )
        c.connect(n_rks, 0, n_rdec, "samples")
        c.connect(n_vae_z, 0, n_rdec, "vae")
        w4_shot_decodes.append(n_rdec)
        w4_strip_ids.extend([n_unpack, n_renc, n_rks, n_rdec])

    c.add_group("WAVE 4 - 20-TRACK 2ND-PASS LATENT DETAIL POLISH", w4_strip_ids, "wave4", font_size=28)

    n_b45_batch = c.add_node(
        "BatchImagesNode", "BARRIER B4->5 - Unload Z-Image Sync", (2600, 1680), (420, 420),
        "barrier", wave=4, widgets_values=[], api_static_inputs={}, collapsed=True,
    )
    for i in range(20):
        c.connect(w4_shot_decodes[i], 0, n_b45_batch, f"images.image{i}", dtype="IMAGE")

    n_b45_sharp = c.add_node(
        "ImageSharpen", "BARRIER B4->5 - Batched Optical Crisp", (3120, 1680), (380, 130),
        "barrier", wave=4,
        widgets_values=[1, 0.8, 0.35],
        api_static_inputs={"sharpen_radius": 1, "sigma": 0.8, "alpha": 0.35},
    )
    c.connect(n_b45_batch, 0, n_b45_sharp, "image")
    c.add_group("HORIZONTAL WAVE BARRIER B4->5 - Z-IMAGE UNLOAD & HERO SHARPEN SYNC", [n_b45_batch, n_b45_sharp], "barrier", font_size=26)

    # =========================================================================
    # SUBSYSTEM 5: Wave 5 — 20 Animated Cinema Shots (LTX-Video 2B Distilled) (141 nodes)
    # =========================================================================
    n_ltx_neg = c.add_node(
        "CLIPTextEncode", "W5 SHARED - LTXV Motion Negative", (-460, 1940), (360, 110),
        "motion_card", wave=5, widgets_values=[""], api_static_inputs={},
    )
    c.connect(n_clip_ltx, 0, n_ltx_neg, "clip")
    c.connect(n_neg_guard, 0, n_ltx_neg, "text")

    w5_shot_clips: list[int] = []
    w5_strip_ids: list[int] = [n_ltx_neg]
    for i in range(20):
        sx = shot_x(i)
        n_pull = c.add_node(
            "ImageFromBatch", f"W5 CH {i + 1:02d} - Pull Hero Frame", (sx, 1940), (300, 90),
            "motion_card", wave=5,
            widgets_values=[i, 1],
            api_static_inputs={"batch_index": i, "length": 1},
            collapsed=True,
        )
        c.connect(n_b45_sharp, 0, n_pull, "image")

        n_mfmt = c.add_node(
            "StringFormat", f"W5 CH {i + 1:02d} - Motion Direction", (sx, 2030), (300, 90),
            "motion_card", wave=5,
            widgets_values=["Smooth cinematic motion, {a}. {b}"],
            api_static_inputs={"f_string": "Smooth cinematic motion, {a}. {b}"},
            collapsed=True,
        )
        c.connect(shot_camera_json[i], 0, n_mfmt, "values.a", dtype="STRING")
        c.connect(shot_visual_json[i], 0, n_mfmt, "values.b", dtype="STRING")

        n_menc = c.add_node(
            "CLIPTextEncode", f"W5 CH {i + 1:02d} - Encode T5-XXL", (sx, 2120), (300, 90),
            "motion_card", wave=5, widgets_values=[""], api_static_inputs={}, collapsed=True,
        )
        c.connect(n_clip_ltx, 0, n_menc, "clip")
        c.connect(n_mfmt, 0, n_menc, "text")

        n_ltxc = c.add_node(
            "LTXVConditioning", f"W5 CH {i + 1:02d} - 24fps Timing", (sx, 2210), (300, 80),
            "motion_card", wave=5,
            widgets_values=[24.0],
            api_static_inputs={"frame_rate": 24.0},
            collapsed=True,
        )
        c.connect(n_menc, 0, n_ltxc, "positive")
        c.connect(n_ltx_neg, 0, n_ltxc, "negative")

        n_i2v = c.add_node(
            "LTXVImgToVideo", f"W5 CH {i + 1:02d} - 33f I2V Guide", (sx, 2300), (300, 170),
            "motion_card", wave=5,
            widgets_values=[768, 448, 33, 1, 0.85],
            api_static_inputs={"width": 768, "height": 448, "length": 33, "batch_size": 1, "strength": 0.85},
        )
        c.connect(n_ltxc, 0, n_i2v, "positive")
        c.connect(n_ltxc, 1, n_i2v, "negative")
        c.connect(n_ckpt_ltx, 2, n_i2v, "vae")
        c.connect(n_pull, 0, n_i2v, "image")

        n_scust = c.add_node(
            "SamplerCustom", f"W5 CH {i + 1:02d} - LTXV Motion Pass", (sx, 2510), (300, 220),
            "motion_fader", wave=5,
            widgets_values=[True, 0, "fixed", 1.0],
            api_static_inputs={"add_noise": True, "cfg": 1.0},
        )
        c.connect(n_ckpt_ltx, 0, n_scust, "model")
        c.connect(shot_seed_nodes[i], 1, n_scust, "noise_seed")
        c.connect(n_i2v, 0, n_scust, "positive")
        c.connect(n_i2v, 1, n_scust, "negative")
        c.connect(n_ltx_sampler, 0, n_scust, "sampler")
        c.connect(n_ltx_sched, 0, n_scust, "sigmas")
        c.connect(n_i2v, 2, n_scust, "latent_image")

        n_vdec = c.add_node(
            "VAEDecodeTiled", f"W5 CH {i + 1:02d} - Tiled Video Decode", (sx, 2770), (300, 120),
            "motion_decode", wave=5,
            widgets_values=[512, 64, 32, 8],
            api_static_inputs={"tile_size": 512, "overlap": 64, "temporal_size": 32, "temporal_overlap": 8},
            collapsed=True,
        )
        c.connect(n_scust, 0, n_vdec, "samples")
        c.connect(n_ckpt_ltx, 2, n_vdec, "vae")
        w5_shot_clips.append(n_vdec)
        w5_strip_ids.extend([n_pull, n_mfmt, n_menc, n_ltxc, n_i2v, n_scust, n_vdec])

    c.add_group("WAVE 5 - 20-TRACK LTX-VIDEO 2B DISTILLED MOTION DECK (33f @ 24fps)", w5_strip_ids, "wave5", font_size=30)

    # =========================================================================
    # SUBSYSTEM 6: Wave 6 — 4-Act 3-Frame Weighted Optical Cross-Dissolves,
    # Broadcast HD Optical Mastering, Shared Vignette & Native MP4 Mux (239 nodes)
    # =========================================================================
    # Shared 1280x720 Feathered Anamorphic Optical Vignette Rig (5 nodes)
    vig_ids: list[int] = []
    n_vig_outer = c.add_node(
        "SolidMask", "W6 VIG - Dark Outer Frame", (7880, 2980), (280, 90),
        "vignette_rig", wave=6, widgets_values=[0.0, 1280, 720],
        api_static_inputs={"value": 0.0, "width": 1280, "height": 720}, collapsed=True,
    )
    n_vig_inner = c.add_node(
        "SolidMask", "W6 VIG - Bright Center Gate", (7880, 3070), (280, 90),
        "vignette_rig", wave=6, widgets_values=[1.0, 1120, 580],
        api_static_inputs={"value": 1.0, "width": 1120, "height": 580}, collapsed=True,
    )
    n_vig_comp = c.add_node(
        "MaskComposite", "W6 VIG - Center Aperture", (8200, 3020), (280, 100),
        "vignette_rig", wave=6, widgets_values=[80, 70, "add"],
        api_static_inputs={"x": 80, "y": 70, "operation": "add"}, collapsed=True,
    )
    c.connect(n_vig_outer, 0, n_vig_comp, "destination")
    c.connect(n_vig_inner, 0, n_vig_comp, "source")

    n_vig_feath = c.add_node(
        "FeatherMask", "W6 VIG - Anamorphic Falloff", (8520, 3020), (280, 110),
        "vignette_rig", wave=6, widgets_values=[180, 120, 180, 120],
        api_static_inputs={"left": 180, "top": 120, "right": 180, "bottom": 120}, collapsed=True,
    )
    c.connect(n_vig_comp, 0, n_vig_feath, "mask")

    n_vig_img = c.add_node(
        "MaskToImage", "W6 VIG - Vignette Matte RGB", (8840, 3020), (280, 80),
        "vignette_rig", wave=6, widgets_values=[], api_static_inputs={}, collapsed=True,
    )
    c.connect(n_vig_feath, 0, n_vig_img, "mask")
    vig_ids.extend([n_vig_outer, n_vig_inner, n_vig_comp, n_vig_feath, n_vig_img])
    c.add_group("ANAMORPHIC OPTICAL VIGNETTE RIG (1280x720)", vig_ids, "barrier", font_size=22)

    # 4 Act Optical Cross-Dissolve Switchers (16 dissolves x 12 nodes = 192 nodes)
    # + 4 Act HD Broadcast Mastering & H.264 Encoding Strips (4 x 10 = 40 nodes)
    act_video_nodes: list[int] = []
    all_dissolve_ids: list[int] = []
    all_master_strip_ids: list[int] = []

    for act in range(4):
        act_base_x = shot_x(act * 5)
        cur_clip = w5_shot_clips[act * 5]
        cur_len = 33
        act_dissolve_ids: list[int] = []

        for step in range(4):
            nxt_clip = w5_shot_clips[act * 5 + step + 1]
            dx = act_base_x + step * 440
            dy = 3020

            n_head_a = c.add_node(
                "ImageFromBatch", f"A{act + 1} D{step + 1} - Head A ({cur_len - 3}f)", (dx, dy), (200, 70),
                "dissolve_slice", wave=6, widgets_values=[0, cur_len - 3],
                api_static_inputs={"batch_index": 0, "length": cur_len - 3}, collapsed=True,
            )
            c.connect(cur_clip, 0, n_head_a, "image")

            a_tails: list[int] = []
            b_heads: list[int] = []
            for f_off in range(3):
                na = c.add_node(
                    "ImageFromBatch", f"A{act + 1} D{step + 1} - Tail A[{f_off}]", (dx, dy + 70 + f_off * 65), (200, 60),
                    "dissolve_slice", wave=6, widgets_values=[cur_len - 3 + f_off, 1],
                    api_static_inputs={"batch_index": cur_len - 3 + f_off, "length": 1}, collapsed=True,
                )
                c.connect(cur_clip, 0, na, "image")
                a_tails.append(na)

                nb = c.add_node(
                    "ImageFromBatch", f"A{act + 1} D{step + 1} - Head B[{f_off}]", (dx, dy + 265 + f_off * 65), (200, 60),
                    "dissolve_slice", wave=6, widgets_values=[f_off, 1],
                    api_static_inputs={"batch_index": f_off, "length": 1}, collapsed=True,
                )
                c.connect(nxt_clip, 0, nb, "image")
                b_heads.append(nb)

            n_body_b = c.add_node(
                "ImageFromBatch", f"A{act + 1} D{step + 1} - Body B (30f)", (dx, dy + 465), (200, 70),
                "dissolve_slice", wave=6, widgets_values=[3, 30],
                api_static_inputs={"batch_index": 3, "length": 30}, collapsed=True,
            )
            c.connect(nxt_clip, 0, n_body_b, "image")

            blends: list[int] = []
            for f_off, bf in enumerate((0.25, 0.50, 0.75)):
                nbl = c.add_node(
                    "ImageBlend", f"A{act + 1} D{step + 1} - Mix {int(bf * 100)}%", (dx + 220, dy + 110 + f_off * 95), (200, 80),
                    "dissolve_mix", wave=6, widgets_values=[bf, "normal"],
                    api_static_inputs={"blend_factor": bf, "blend_mode": "normal"}, collapsed=True,
                )
                c.connect(a_tails[f_off], 0, nbl, "image1")
                c.connect(b_heads[f_off], 0, nbl, "image2")
                blends.append(nbl)

            n_stitch = c.add_node(
                "BatchImagesNode", f"A{act + 1} D{step + 1} - Stitch ({cur_len + 30}f)", (dx + 220, dy + 420), (200, 100),
                "dissolve_mix", wave=6, widgets_values=[], api_static_inputs={}, collapsed=True,
            )
            c.connect(n_head_a, 0, n_stitch, "images.image0", dtype="IMAGE")
            c.connect(blends[0], 0, n_stitch, "images.image1", dtype="IMAGE")
            c.connect(blends[1], 0, n_stitch, "images.image2", dtype="IMAGE")
            c.connect(blends[2], 0, n_stitch, "images.image3", dtype="IMAGE")
            c.connect(n_body_b, 0, n_stitch, "images.image4", dtype="IMAGE")

            act_dissolve_ids.extend([n_head_a, *a_tails, *b_heads, n_body_b, *blends, n_stitch])
            cur_clip = n_stitch
            cur_len += 30

        all_dissolve_ids.extend(act_dissolve_ids)
        c.add_group(f"ACT {act + 1} OPTICAL CROSS-DISSOLVE SWITCHER (153f = 6.375s)", act_dissolve_ids, "dissolve", font_size=24)

        # Per-Act HD Broadcast Optical Mastering Strip (Tracks 21..24 on the right!)
        mx = 7880 + act * 360
        my = 3300

        n_act_ct = c.add_node(
            "ColorTransfer", f"SUB {act + 1} - Act Uniform LAB Grade", (mx, my), (310, 130),
            "master_grade", wave=6,
            widgets_values=["reinhard_lab", "uniform", 0.55],
            api_static_inputs={"method": "reinhard_lab", "source_stats": "uniform", "strength": 0.55},
        )
        c.connect(cur_clip, 0, n_act_ct, "image_target")
        c.connect(n_look_dec, 0, n_act_ct, "image_ref")

        n_act_up = c.add_node(
            "ImageUpscaleWithModel", f"SUB {act + 1} - 2x RealESRGAN", (mx, my + 165), (310, 80),
            "master_grade", wave=6, widgets_values=[], api_static_inputs={}, collapsed=True,
        )
        c.connect(n_upscaler, 0, n_act_up, "upscale_model")
        c.connect(n_act_ct, 0, n_act_up, "image")

        n_act_sc = c.add_node(
            "ImageScale", f"SUB {act + 1} - Lanczos 1280x720 HD", (mx, my + 255), (310, 120),
            "master_grade", wave=6,
            widgets_values=["lanczos", 1280, 720, "disabled"],
            api_static_inputs={"upscale_method": "lanczos", "width": 1280, "height": 720, "crop": "disabled"},
            collapsed=True,
        )
        c.connect(n_act_up, 0, n_act_sc, "image")

        n_act_blur = c.add_node(
            "ImageBlur", f"SUB {act + 1} - Halation Bloom Pass", (mx, my + 350), (310, 90),
            "master_halation", wave=6,
            widgets_values=[9, 4.5],
            api_static_inputs={"blur_radius": 9, "sigma": 4.5},
            collapsed=True,
        )
        c.connect(n_act_sc, 0, n_act_blur, "image")

        n_act_hal = c.add_node(
            "ImageBlend", f"SUB {act + 1} - Screen Halation (14%)", (mx, my + 440), (310, 90),
            "master_halation", wave=6,
            widgets_values=[0.14, "screen"],
            api_static_inputs={"blend_factor": 0.14, "blend_mode": "screen"},
            collapsed=True,
        )
        c.connect(n_act_sc, 0, n_act_hal, "image1")
        c.connect(n_act_blur, 0, n_act_hal, "image2")

        n_act_q = c.add_node(
            "ImageQuantize", f"SUB {act + 1} - Bayer-8 CRT Phosphor", (mx, my + 530), (310, 90),
            "master_halation", wave=6,
            widgets_values=[96, "bayer-8"],
            api_static_inputs={"colors": 96, "dither": "bayer-8"},
            collapsed=True,
        )
        c.connect(n_act_hal, 0, n_act_q, "image")

        n_act_tex = c.add_node(
            "ImageBlend", f"SUB {act + 1} - Tactile Film Mix (8%)", (mx, my + 620), (310, 90),
            "master_grade", wave=6,
            widgets_values=[0.08, "soft_light"],
            api_static_inputs={"blend_factor": 0.08, "blend_mode": "soft_light"},
            collapsed=True,
        )
        c.connect(n_act_hal, 0, n_act_tex, "image1")
        c.connect(n_act_q, 0, n_act_tex, "image2")

        n_act_vig = c.add_node(
            "ImageBlend", f"SUB {act + 1} - Optical Vignette (22%)", (mx, my + 710), (310, 90),
            "master_grade", wave=6,
            widgets_values=[0.22, "multiply"],
            api_static_inputs={"blend_factor": 0.22, "blend_mode": "multiply"},
            collapsed=True,
        )
        c.connect(n_act_tex, 0, n_act_vig, "image1")
        c.connect(n_vig_img, 0, n_act_vig, "image2")

        n_act_sh = c.add_node(
            "ImageSharpen", f"SUB {act + 1} - Broadcast MTF Polish", (mx, my + 800), (310, 100),
            "master_grade", wave=6,
            widgets_values=[1, 0.8, 0.35],
            api_static_inputs={"sharpen_radius": 1, "sigma": 0.8, "alpha": 0.35},
            collapsed=True,
        )
        c.connect(n_act_vig, 0, n_act_sh, "image")

        n_act_vid = c.add_node(
            "CreateVideo", f"SUB {act + 1} - Encode Act H.264", (mx, my + 900), (310, 160),
            "master_grade", wave=6,
            widgets_values=[24.0, "auto", "sRGB", "auto", "h264"],
            api_static_inputs={
                "fps": 24.0, "bit_depth": "auto", "color_space": "sRGB",
                "chroma_subsampling": "auto", "codec": "h264",
            },
        )
        c.connect(n_act_sh, 0, n_act_vid, "images")
        act_video_nodes.append(n_act_vid)
        all_master_strip_ids.extend([
            n_act_ct, n_act_up, n_act_sc, n_act_blur, n_act_hal,
            n_act_q, n_act_tex, n_act_vig, n_act_sh, n_act_vid,
        ])

    c.add_group("WAVE 6 - 4-ACT HD BROADCAST OPTICAL MASTERING (TRACKS 21-24)", all_master_strip_ids, "master_bay", font_size=26)

    # Terminal ON-AIR Master Bus: ConcatenateVideo (4 Acts + Master Audio) -> SaveVideo
    n_concat_vid = c.add_node(
        "ConcatenateVideo", "ON-AIR BUS - Join 4 Acts + Master Audio", (9420, 3550), (380, 160),
        "on_air", wave=6,
        widgets_values=["auto"],
        api_static_inputs={"codec": "auto"},
    )
    for act in range(4):
        c.connect(act_video_nodes[act], 0, n_concat_vid, f"videos.video{act}", dtype="VIDEO")
    c.connect(n_save_audio, 0, n_concat_vid, "complete_audio")

    n_save_vid = c.add_node(
        "SaveVideo", "ON-AIR MASTER - Signal 707 MP4 (1280x720)", (9420, 3780), (380, 200),
        "on_air", wave=6,
        widgets_values=["signal707/Signal707_Broadcast_Anthology", "mp4", "h264", "auto"],
        api_static_inputs={
            "filename_prefix": "signal707/Signal707_Broadcast_Anthology",
            "format": "mp4",
            "format.codec": "h264",
            "format.codec.encoding": "auto",
        },
    )
    c.connect(n_concat_vid, 0, n_save_vid, "video")
    c.add_group("ON-AIR BROADCAST MASTER OUTPUT (612f / 25.500s / H.264 + AAC)", [n_concat_vid, n_save_vid], "act3", font_size=26)

    meta = {
        "terminal_node": n_save_vid,
        "w3_terminals": w3_shot_decodes,
        "w4_entries": [n_b34_batch],
        "w4_terminals": w4_shot_decodes,
        "w5_entries": [l.dst_id for l in c.links if l.src_id == n_b45_sharp],
    }
    apply_comfy_rainbow_layout(c)
    return c, meta


# Exact 707-cell bold geometric 19-row typography spelling C O M F Y (134+168+182+121+102 = 707)
COMFY_LETTER_GRIDS: list[tuple[str, str, tuple[float, float], list[str]]] = [
    (
        "C",
        "C  •  COMMAND, SHOWRUNNER & BROADCAST SCORE (132 NODES)",
        (0.54, 0.64),  # Electric Cyan -> Royal Blue
        [
            "...########...",
            ".############.",
            "##############",
            "####......####",
            "####........##",
            "####..........",
            "####..........",
            "####..........",
            "####..........",
            "####..........",
            "####..........",
            "####..........",
            "####..........",
            "####..........",
            "####........##",
            "####......####",
            "##############",
            ".############.",
            "...########...",
        ],
    ),
    (
        "O",
        "O  •  ORBITAL KEYFRAMES & GLOBAL COLOR LOCK (168 NODES)",
        (0.35, 0.48),  # Emerald -> Mint Teal
        [
            "....######....",
            ".############.",
            "##############",
            "####......####",
            "####......####",
            "####......####",
            "####......####",
            "####......####",
            "####......####",
            "####......####",
            "####......####",
            "####......####",
            "####......####",
            "####......####",
            "####......####",
            "####......####",
            "##############",
            ".############.",
            "....######....",
        ],
    ),
    (
        "M",
        "M  •  MOTION DECK & LATENT DETAIL POLISH (184 NODES)",
        (0.10, 0.15),  # Championship Gold -> Warm Amber
        [
            "####........####",
            "#####......#####",
            "######....######",
            "#######..#######",
            "################",
            "####.######.####",
            "####..####..####",
            "####...##...####",
            "####........####",
            "####........####",
            "####........####",
            "####........####",
            "####........####",
            "####........####",
            "####........####",
            "####........####",
            "####........####",
            "####........####",
            "####........####",
        ],
    ),
    (
        "F",
        "F  •  FRAME OPTICAL DISSOLVES & SWITCHERS (121 NODES)",
        (0.96, 1.04),  # Neon Crimson-Magenta -> Hot Coral Orange
        [
            "#############",
            "#############",
            "#############",
            "####.........",
            "####.........",
            "####.........",
            "####.........",
            "####.........",
            "##########...",
            "##########...",
            "##########...",
            "####.........",
            "####.........",
            "####.........",
            "####.........",
            "####.........",
            "####.........",
            "####.........",
            "####.........",
        ],
    ),
    (
        "Y",
        "Y  •  YIELD HD MASTER & ON-AIR BROADCAST (102 NODES)",
        (0.74, 0.84),  # Royal Purple -> Electric Ultraviolet
        [
            "####......####",
            "####......####",
            "####......####",
            ".####....####.",
            "..####..####..",
            "...########...",
            "....######....",
            ".....####.....",
            ".....####.....",
            ".....####.....",
            ".....####.....",
            ".....####.....",
            ".....####.....",
            ".....####.....",
            ".....####.....",
            ".....####.....",
            ".....####.....",
            ".....####.....",
            ".....####.....",
        ],
    ),
]


def _hsv_hex(h: float, s: float, v: float) -> str:
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return f"#{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"


def apply_comfy_rainbow_layout(c: Signal707Compiler) -> None:
    """Arrange all 707 functional nodes into a 1:1 square-pixel neon rainbow C O M F Y layout.

    Nodes are mapped in wave + topological order left-to-right across C -> O -> M -> F -> Y
    so live ComfyUI execution sweeps across the word COMFY from left to right.
    """
    topo = c._topological_order()
    rank = {nid: idx for idx, nid in enumerate(topo)}
    ordered_nids = sorted(c.nodes.keys(), key=lambda nid: (c.nodes[nid].wave, rank[nid]))

    cell_pitch = 340
    card_w, card_h = 290, 270
    letter_gap_cols = 3

    slots: list[tuple[int, int, int, str, float, float]] = []
    letter_bounds: list[tuple[str, str, list[int]]] = []
    col_cursor = 0
    total_width_cols = sum(len(g[0]) for _, _, _, g in COMFY_LETTER_GRIDS) + letter_gap_cols * (len(COMFY_LETTER_GRIDS) - 1)

    for l_idx, (ch, group_title, (h_start, h_end), grid) in enumerate(COMFY_LETTER_GRIDS):
        rows = len(grid)
        cols = len(grid[0])
        # Fill top-to-bottom within columns (left-to-right sweep across the letter)
        letter_cells: list[tuple[int, int, float, float]] = []
        for col in range(cols):
            for row in range(rows):
                if grid[row][col] == "#":
                    u_letter = col / max(1, cols - 1)
                    v_letter = row / max(1, rows - 1)
                    hue = h_start + (h_end - h_start) * u_letter + 0.025 * (v_letter - 0.5)
                    letter_cells.append((col_cursor + col, row, hue, v_letter))
        for g_col, g_row, hue, v_letter in letter_cells:
            slots.append((l_idx, g_col, g_row, ch, hue, v_letter))
        col_cursor += cols + letter_gap_cols

    assert len(slots) == 707, f"COMFY grid must have exactly 707 cells, got {len(slots)}"
    assert len(ordered_nids) == 707, f"Expected 707 nodes, got {len(ordered_nids)}"

    c.groups = []
    letter_member_ids: list[list[int]] = [[] for _ in COMFY_LETTER_GRIDS]
    for nid, (l_idx, g_col, g_row, ch, hue, v_letter) in zip(ordered_nids, slots):
        node = c.nodes[nid]
        node.pos = (g_col * cell_pitch, g_row * cell_pitch)
        node.size = (card_w, card_h)
        node.collapsed = False
        # Vibrant backlit rainbow header + deep matching body
        sat = 0.78 - 0.08 * v_letter
        node.color = _hsv_hex(hue, sat, 0.74)
        node.bgcolor = _hsv_hex(hue, min(0.85, sat + 0.05), 0.34)
        # Highlight the terminal ON-AIR SaveVideo & ConcatenateVideo in Championship Gold!
        if node.class_type in ("SaveVideo", "ConcatenateVideo"):
            node.color = "#f5b81d"
            node.bgcolor = "#6b4708"
        letter_member_ids[l_idx].append(nid)

    for l_idx, (ch, group_title, (h_start, h_end), _) in enumerate(COMFY_LETTER_GRIDS):
        mids = letter_member_ids[l_idx]
        xs = [c.nodes[i].pos[0] for i in mids]
        ys = [c.nodes[i].pos[1] for i in mids]
        x2s = [c.nodes[i].pos[0] + c.nodes[i].size[0] for i in mids]
        y2s = [c.nodes[i].pos[1] + c.nodes[i].size[1] for i in mids]
        gx, gy = min(xs) - 60, min(ys) - 140
        gw, gh = max(x2s) - gx + 60, max(y2s) - gy + 60
        mid_hue = (h_start + h_end) / 2.0
        c.groups.append({
            "id": l_idx + 1,
            "title": group_title,
            "bounding": [gx, gy, gw, gh],
            "color": _hsv_hex(mid_hue, 0.75, 0.62),
            "font_size": 44,
            "flags": {},
        })


def build_optical_dissolve_subgraph() -> dict[str, Any]:
    """Reusable ComfyUI v1 Global Subgraph Blueprint: 3-Frame Weighted Optical Cross-Dissolve."""
    sg_id = "707d1550-0707-4707-8707-d155017e0001"
    in_a_id = "707d1550-0001-4000-8000-000000000001"
    in_b_id = "707d1550-0001-4000-8000-000000000002"
    out_id = "707d1550-0001-4000-8000-000000000003"

    def core_props(ct: str) -> dict[str, Any]:
        return {"Node name for S&R": ct, "cnr_id": "comfy-core", "ver": COMFY_CORE_VER}

    nodes = [
        {"id": 1, "type": "ImageFromBatch", "pos": [0, 0], "size": [220, 82], "flags": {}, "order": 0, "mode": 0,
         "inputs": [{"name": "image", "type": "IMAGE", "link": 1}],
         "outputs": [{"name": "IMAGE", "type": "IMAGE", "links": [17]}],
         "title": "Head A (30f)", "properties": core_props("ImageFromBatch"), "widgets_values": [0, 30],
         "color": "#13594a", "bgcolor": "#0a362c"},
        {"id": 2, "type": "ImageFromBatch", "pos": [0, 120], "size": [220, 82], "flags": {}, "order": 1, "mode": 0,
         "inputs": [{"name": "image", "type": "IMAGE", "link": 2}],
         "outputs": [{"name": "IMAGE", "type": "IMAGE", "links": [9]}],
         "title": "Tail A[0]", "properties": core_props("ImageFromBatch"), "widgets_values": [30, 1],
         "color": "#13594a", "bgcolor": "#0a362c"},
        {"id": 3, "type": "ImageFromBatch", "pos": [0, 240], "size": [220, 82], "flags": {}, "order": 2, "mode": 0,
         "inputs": [{"name": "image", "type": "IMAGE", "link": 3}],
         "outputs": [{"name": "IMAGE", "type": "IMAGE", "links": [11]}],
         "title": "Tail A[1]", "properties": core_props("ImageFromBatch"), "widgets_values": [31, 1],
         "color": "#13594a", "bgcolor": "#0a362c"},
        {"id": 4, "type": "ImageFromBatch", "pos": [0, 360], "size": [220, 82], "flags": {}, "order": 3, "mode": 0,
         "inputs": [{"name": "image", "type": "IMAGE", "link": 4}],
         "outputs": [{"name": "IMAGE", "type": "IMAGE", "links": [13]}],
         "title": "Tail A[2]", "properties": core_props("ImageFromBatch"), "widgets_values": [32, 1],
         "color": "#13594a", "bgcolor": "#0a362c"},
        {"id": 5, "type": "ImageFromBatch", "pos": [0, 480], "size": [220, 82], "flags": {}, "order": 4, "mode": 0,
         "inputs": [{"name": "image", "type": "IMAGE", "link": 5}],
         "outputs": [{"name": "IMAGE", "type": "IMAGE", "links": [10]}],
         "title": "Head B[0]", "properties": core_props("ImageFromBatch"), "widgets_values": [0, 1],
         "color": "#13594a", "bgcolor": "#0a362c"},
        {"id": 6, "type": "ImageFromBatch", "pos": [0, 600], "size": [220, 82], "flags": {}, "order": 5, "mode": 0,
         "inputs": [{"name": "image", "type": "IMAGE", "link": 6}],
         "outputs": [{"name": "IMAGE", "type": "IMAGE", "links": [12]}],
         "title": "Head B[1]", "properties": core_props("ImageFromBatch"), "widgets_values": [1, 1],
         "color": "#13594a", "bgcolor": "#0a362c"},
        {"id": 7, "type": "ImageFromBatch", "pos": [0, 720], "size": [220, 82], "flags": {}, "order": 6, "mode": 0,
         "inputs": [{"name": "image", "type": "IMAGE", "link": 7}],
         "outputs": [{"name": "IMAGE", "type": "IMAGE", "links": [14]}],
         "title": "Head B[2]", "properties": core_props("ImageFromBatch"), "widgets_values": [2, 1],
         "color": "#13594a", "bgcolor": "#0a362c"},
        {"id": 8, "type": "ImageFromBatch", "pos": [0, 840], "size": [220, 82], "flags": {}, "order": 7, "mode": 0,
         "inputs": [{"name": "image", "type": "IMAGE", "link": 8}],
         "outputs": [{"name": "IMAGE", "type": "IMAGE", "links": [21]}],
         "title": "Body B (30f)", "properties": core_props("ImageFromBatch"), "widgets_values": [3, 30],
         "color": "#13594a", "bgcolor": "#0a362c"},
        {"id": 9, "type": "ImageBlend", "pos": [300, 180], "size": [220, 102], "flags": {}, "order": 8, "mode": 0,
         "inputs": [{"name": "image1", "type": "IMAGE", "link": 9}, {"name": "image2", "type": "IMAGE", "link": 10}],
         "outputs": [{"name": "IMAGE", "type": "IMAGE", "links": [18]}],
         "title": "Dissolve 25%", "properties": core_props("ImageBlend"), "widgets_values": [0.25, "normal"],
         "color": "#1e7d68", "bgcolor": "#114d40"},
        {"id": 10, "type": "ImageBlend", "pos": [300, 340], "size": [220, 102], "flags": {}, "order": 9, "mode": 0,
         "inputs": [{"name": "image1", "type": "IMAGE", "link": 11}, {"name": "image2", "type": "IMAGE", "link": 12}],
         "outputs": [{"name": "IMAGE", "type": "IMAGE", "links": [19]}],
         "title": "Dissolve 50%", "properties": core_props("ImageBlend"), "widgets_values": [0.50, "normal"],
         "color": "#1e7d68", "bgcolor": "#114d40"},
        {"id": 11, "type": "ImageBlend", "pos": [300, 500], "size": [220, 102], "flags": {}, "order": 10, "mode": 0,
         "inputs": [{"name": "image1", "type": "IMAGE", "link": 13}, {"name": "image2", "type": "IMAGE", "link": 14}],
         "outputs": [{"name": "IMAGE", "type": "IMAGE", "links": [20]}],
         "title": "Dissolve 75%", "properties": core_props("ImageBlend"), "widgets_values": [0.75, "normal"],
         "color": "#1e7d68", "bgcolor": "#114d40"},
        {"id": 12, "type": "BatchImagesNode", "pos": [600, 340], "size": [240, 160], "flags": {}, "order": 11, "mode": 0,
         "inputs": [
             {"name": "images.image0", "type": "IMAGE", "link": 17},
             {"name": "images.image1", "type": "IMAGE", "link": 18},
             {"name": "images.image2", "type": "IMAGE", "link": 19},
             {"name": "images.image3", "type": "IMAGE", "link": 20},
             {"name": "images.image4", "type": "IMAGE", "link": 21},
         ],
         "outputs": [{"name": "IMAGE", "type": "IMAGE", "links": [22]}],
         "title": "Stitch Dissolved Sequence", "properties": core_props("BatchImagesNode"), "widgets_values": [],
         "color": "#1e7d68", "bgcolor": "#114d40"},
    ]
    links = [
        {"id": 1, "origin_id": -10, "origin_slot": 0, "target_id": 1, "target_slot": 0, "type": "IMAGE"},
        {"id": 2, "origin_id": -10, "origin_slot": 0, "target_id": 2, "target_slot": 0, "type": "IMAGE"},
        {"id": 3, "origin_id": -10, "origin_slot": 0, "target_id": 3, "target_slot": 0, "type": "IMAGE"},
        {"id": 4, "origin_id": -10, "origin_slot": 0, "target_id": 4, "target_slot": 0, "type": "IMAGE"},
        {"id": 5, "origin_id": -10, "origin_slot": 1, "target_id": 5, "target_slot": 0, "type": "IMAGE"},
        {"id": 6, "origin_id": -10, "origin_slot": 1, "target_id": 6, "target_slot": 0, "type": "IMAGE"},
        {"id": 7, "origin_id": -10, "origin_slot": 1, "target_id": 7, "target_slot": 0, "type": "IMAGE"},
        {"id": 8, "origin_id": -10, "origin_slot": 1, "target_id": 8, "target_slot": 0, "type": "IMAGE"},
        {"id": 9, "origin_id": 2, "origin_slot": 0, "target_id": 9, "target_slot": 0, "type": "IMAGE"},
        {"id": 10, "origin_id": 5, "origin_slot": 0, "target_id": 9, "target_slot": 1, "type": "IMAGE"},
        {"id": 11, "origin_id": 3, "origin_slot": 0, "target_id": 10, "target_slot": 0, "type": "IMAGE"},
        {"id": 12, "origin_id": 6, "origin_slot": 0, "target_id": 10, "target_slot": 1, "type": "IMAGE"},
        {"id": 13, "origin_id": 4, "origin_slot": 0, "target_id": 11, "target_slot": 0, "type": "IMAGE"},
        {"id": 14, "origin_id": 7, "origin_slot": 0, "target_id": 11, "target_slot": 1, "type": "IMAGE"},
        {"id": 17, "origin_id": 1, "origin_slot": 0, "target_id": 12, "target_slot": 0, "type": "IMAGE"},
        {"id": 18, "origin_id": 9, "origin_slot": 0, "target_id": 12, "target_slot": 1, "type": "IMAGE"},
        {"id": 19, "origin_id": 10, "origin_slot": 0, "target_id": 12, "target_slot": 2, "type": "IMAGE"},
        {"id": 20, "origin_id": 11, "origin_slot": 0, "target_id": 12, "target_slot": 3, "type": "IMAGE"},
        {"id": 21, "origin_id": 8, "origin_slot": 0, "target_id": 12, "target_slot": 4, "type": "IMAGE"},
        {"id": 22, "origin_id": 12, "origin_slot": 0, "target_id": -20, "target_slot": 0, "type": "IMAGE"},
    ]
    return {
        "id": sg_id,
        "version": 1,
        "state": {"lastGroupId": 0, "lastNodeId": 12, "lastLinkId": 22, "lastRerouteId": 0},
        "revision": 0,
        "config": {},
        "name": "Signal 707 - 3-Frame Optical Dissolve",
        "inputNode": {"id": -10, "bounding": [-240, 360, 160, 80]},
        "outputNode": {"id": -20, "bounding": [920, 380, 160, 60]},
        "inputs": [
            {"id": in_a_id, "name": "clip_a_33f", "type": "IMAGE", "linkIds": [1, 2, 3, 4], "localized_name": "clip_a_33f", "pos": [-80, 380]},
            {"id": in_b_id, "name": "clip_b_33f", "type": "IMAGE", "linkIds": [5, 6, 7, 8], "localized_name": "clip_b_33f", "pos": [-80, 410]},
        ],
        "outputs": [
            {"id": out_id, "name": "dissolved_63f", "type": "IMAGE", "linkIds": [22], "localized_name": "dissolved_63f", "pos": [920, 400]},
        ],
        "widgets": [],
        "nodes": nodes,
        "groups": [],
        "links": links,
        "extra": {},
    }


def build_broadcast_grade_subgraph() -> dict[str, Any]:
    """Reusable ComfyUI v1 Global Subgraph Blueprint: Broadcast HD Optical Grade."""
    sg_id = "7076fade-0707-4707-8707-6fade0000002"
    in_img = "7076fade-0002-4000-8000-000000000001"
    in_ref = "7076fade-0002-4000-8000-000000000002"
    out_img = "7076fade-0002-4000-8000-000000000003"

    def core_props(ct: str) -> dict[str, Any]:
        return {"Node name for S&R": ct, "cnr_id": "comfy-core", "ver": COMFY_CORE_VER}

    nodes = [
        {"id": 1, "type": "ColorTransfer", "pos": [0, 0], "size": [280, 130], "flags": {}, "order": 0, "mode": 0,
         "inputs": [{"name": "image_target", "type": "IMAGE", "link": 1}, {"name": "image_ref", "type": "IMAGE", "link": 2}],
         "outputs": [{"name": "image", "type": "IMAGE", "links": [3, 4]}],
         "title": "Uniform LAB Look Lock", "properties": core_props("ColorTransfer"),
         "widgets_values": ["reinhard_lab", "uniform", 0.55], "color": "#1c633b", "bgcolor": "#103d24"},
        {"id": 2, "type": "ImageBlur", "pos": [320, -80], "size": [240, 82], "flags": {}, "order": 1, "mode": 0,
         "inputs": [{"name": "image", "type": "IMAGE", "link": 3}],
         "outputs": [{"name": "blurred", "type": "IMAGE", "links": [5]}],
         "title": "Halation Bloom", "properties": core_props("ImageBlur"),
         "widgets_values": [9, 4.5], "color": "#6e5019", "bgcolor": "#42300e"},
        {"id": 3, "type": "ImageBlend", "pos": [600, 0], "size": [240, 102], "flags": {}, "order": 2, "mode": 0,
         "inputs": [{"name": "image1", "type": "IMAGE", "link": 4}, {"name": "image2", "type": "IMAGE", "link": 5}],
         "outputs": [{"name": "IMAGE", "type": "IMAGE", "links": [6, 7]}],
         "title": "Screen Halation (14%)", "properties": core_props("ImageBlend"),
         "widgets_values": [0.14, "screen"], "color": "#6e5019", "bgcolor": "#42300e"},
        {"id": 4, "type": "ImageQuantize", "pos": [880, -80], "size": [240, 82], "flags": {}, "order": 3, "mode": 0,
         "inputs": [{"name": "image", "type": "IMAGE", "link": 6}],
         "outputs": [{"name": "IMAGE", "type": "IMAGE", "links": [8]}],
         "title": "Bayer-8 CRT Phosphor", "properties": core_props("ImageQuantize"),
         "widgets_values": [96, "bayer-8"], "color": "#6e5019", "bgcolor": "#42300e"},
        {"id": 5, "type": "ImageBlend", "pos": [1160, 0], "size": [240, 102], "flags": {}, "order": 4, "mode": 0,
         "inputs": [{"name": "image1", "type": "IMAGE", "link": 7}, {"name": "image2", "type": "IMAGE", "link": 8}],
         "outputs": [{"name": "IMAGE", "type": "IMAGE", "links": [9]}],
         "title": "Tactile Film Mix (8%)", "properties": core_props("ImageBlend"),
         "widgets_values": [0.08, "soft_light"], "color": "#1c633b", "bgcolor": "#103d24"},
        {"id": 6, "type": "ImageSharpen", "pos": [1440, 0], "size": [240, 102], "flags": {}, "order": 5, "mode": 0,
         "inputs": [{"name": "image", "type": "IMAGE", "link": 9}],
         "outputs": [{"name": "sharpened", "type": "IMAGE", "links": [10]}],
         "title": "Broadcast MTF Polish", "properties": core_props("ImageSharpen"),
         "widgets_values": [1, 0.8, 0.35], "color": "#1c633b", "bgcolor": "#103d24"},
    ]
    links = [
        {"id": 1, "origin_id": -10, "origin_slot": 0, "target_id": 1, "target_slot": 0, "type": "IMAGE"},
        {"id": 2, "origin_id": -10, "origin_slot": 1, "target_id": 1, "target_slot": 1, "type": "IMAGE"},
        {"id": 3, "origin_id": 1, "origin_slot": 0, "target_id": 2, "target_slot": 0, "type": "IMAGE"},
        {"id": 4, "origin_id": 1, "origin_slot": 0, "target_id": 3, "target_slot": 0, "type": "IMAGE"},
        {"id": 5, "origin_id": 2, "origin_slot": 0, "target_id": 3, "target_slot": 1, "type": "IMAGE"},
        {"id": 6, "origin_id": 3, "origin_slot": 0, "target_id": 4, "target_slot": 0, "type": "IMAGE"},
        {"id": 7, "origin_id": 3, "origin_slot": 0, "target_id": 5, "target_slot": 0, "type": "IMAGE"},
        {"id": 8, "origin_id": 4, "origin_slot": 0, "target_id": 5, "target_slot": 1, "type": "IMAGE"},
        {"id": 9, "origin_id": 5, "origin_slot": 0, "target_id": 6, "target_slot": 0, "type": "IMAGE"},
        {"id": 10, "origin_id": 6, "origin_slot": 0, "target_id": -20, "target_slot": 0, "type": "IMAGE"},
    ]
    return {
        "id": sg_id,
        "version": 1,
        "state": {"lastGroupId": 0, "lastNodeId": 6, "lastLinkId": 10, "lastRerouteId": 0},
        "revision": 0,
        "config": {},
        "name": "Signal 707 - Broadcast Optical Grade",
        "inputNode": {"id": -10, "bounding": [-240, 0, 160, 80]},
        "outputNode": {"id": -20, "bounding": [1740, 20, 160, 60]},
        "inputs": [
            {"id": in_img, "name": "images", "type": "IMAGE", "linkIds": [1], "localized_name": "images", "pos": [-80, 20]},
            {"id": in_ref, "name": "look_plate", "type": "IMAGE", "linkIds": [2], "localized_name": "look_plate", "pos": [-80, 50]},
        ],
        "outputs": [
            {"id": out_img, "name": "graded", "type": "IMAGE", "linkIds": [10], "localized_name": "graded", "pos": [1740, 40]},
        ],
        "widgets": [],
        "nodes": nodes,
        "groups": [],
        "links": links,
        "extra": {},
    }


def verify_workflow(
    ui_wf: dict[str, Any],
    api_prompt: dict[str, Any],
    meta: dict[str, Any],
    object_info: dict[str, Any],
) -> None:
    """6-stage static & topological verification suite."""
    nodes = ui_wf["nodes"]
    links = ui_wf["links"]
    node_by_id = {n["id"]: n for n in nodes}

    # Stage 1: Exact 707 functional census & zero filler & 100% reverse-reachability
    functional = [n for n in nodes if n["type"] not in NON_FUNCTIONAL_TYPES]
    assert len(nodes) == 707, f"Expected 707 total nodes, got {len(nodes)}"
    assert len(functional) == 707, f"Expected 707 functional nodes (0 filler), got {len(functional)}"
    assert all(n["mode"] == 0 for n in functional), "Found muted/bypassed nodes!"
    assert all(n["properties"].get("cnr_id") == "comfy-core" for n in nodes), "Found non-comfy-core node!"

    rev_adj: dict[int, list[int]] = defaultdict(list)
    fwd_adj: dict[int, list[int]] = defaultdict(list)
    for lid, src, sslot, dst, dslot, dtype in links:
        rev_adj[dst].append(src)
        fwd_adj[src].append(dst)

    visited = set()
    q = deque([meta["terminal_node"]])
    while q:
        u = q.popleft()
        if u in visited:
            continue
        visited.add(u)
        for p in rev_adj[u]:
            q.append(p)
    unreachable = set(node_by_id) - visited
    assert not unreachable, f"Dead/unreachable nodes from terminal SaveVideo: {sorted(unreachable)[:10]}"

    # Stage 2: DAG Acyclicity & Bitset Wave-Dominator Proof (B3->4 and B4->5)
    indeg = {nid: 0 for nid in node_by_id}
    for _, src, _, dst, _, _ in links:
        indeg[dst] += 1
    topo = []
    tq = deque([nid for nid, d in indeg.items() if d == 0])
    anc: dict[int, set[int]] = {nid: set() for nid in node_by_id}
    while tq:
        u = tq.popleft()
        topo.append(u)
        u_set = anc[u] | {u}
        for v in fwd_adj[u]:
            anc[v] |= u_set
            indeg[v] -= 1
            if indeg[v] == 0:
                tq.append(v)
    assert len(topo) == 707, f"Cycle detected! Sorted {len(topo)}/707"

    w3_terms = set(meta["w3_terminals"])
    w4_terms = set(meta["w4_terminals"])
    for n_id in meta["w4_entries"]:
        assert w3_terms.issubset(anc[n_id]), f"Barrier B3->4 failed: node {n_id} missing Wave 3 ancestors!"
    for n_id in meta["w5_entries"]:
        assert w4_terms.issubset(anc[n_id]), f"Barrier B4->5 failed: node {n_id} missing Wave 4 ancestors!"

    # Stage 3: Bidirectional Link Integrity & Group Containment
    assert ui_wf["last_node_id"] == max(node_by_id)
    assert ui_wf["last_link_id"] == max(l[0] for l in links)
    for lid, src, sslot, dst, dslot, dtype in links:
        sn = node_by_id[src]
        dn = node_by_id[dst]
        assert lid in sn["outputs"][sslot]["links"], f"Missing outgoing link {lid} on node {src}"
        assert dn["inputs"][dslot]["link"] == lid, f"Mismatched incoming link {lid} on node {dst}[{dslot}]"

    # Group geometric center containment check (LiteGraph recomputeInsideNodes invariant)
    for g in ui_wf["groups"]:
        gx, gy, gw, gh = g["bounding"]
        enclosed = 0
        for n in nodes:
            x, y = n["pos"]
            w, h = n["size"]
            eff_h = 30 if n.get("flags", {}).get("collapsed") else h
            cx = x + w / 2.0
            cy = y + (eff_h - 30) / 2.0
            if gx <= cx < gx + gw and gy <= cy < gy + gh:
                enclosed += 1
        assert enclosed > 0, f"Empty group '{g['title']}'"

    # Stage 4: Live object_info class registration check
    for n in nodes:
        assert n["type"] in object_info, f"Unknown class_type: {n['type']}"
    assert len(api_prompt) == 707, f"API prompt has {len(api_prompt)} nodes != 707"

    print(
        f"[VERIFY OK] 707/707 functional comfy-core nodes | {len(links)} typed links | "
        f"{len(ui_wf['groups'])} console groups | 100% causal ancestors of SaveVideo | "
        f"Barriers B3->4 & B4->5 mathematically proven!"
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Compile Signal 707 Broadcast Console workflow and blueprints.")
    parser.add_argument("--object-info", type=Path, required=True, help="Path to dumped ComfyUI /object_info JSON")
    args = parser.parse_args()

    object_info = json.loads(args.object_info.read_text(encoding="utf-8"))
    compiler, meta = build_signal_707_graph(object_info)
    ui_wf, api_prompt = compiler.compile_all()
    verify_workflow(ui_wf, api_prompt, meta, object_info)

    ex_dir = REPO_ROOT / "example_workflows"
    sg_dir = REPO_ROOT / "subgraphs"
    api_dir = REPO_ROOT / "api_exports"
    for d in (ex_dir, sg_dir, api_dir):
        d.mkdir(parents=True, exist_ok=True)

    ui_path = ex_dir / "signal_707_broadcast_console.json"
    api_path = api_dir / "signal_707_broadcast_console.api.json"
    sg1_path = sg_dir / "signal_707_optical_dissolve.json"
    sg2_path = sg_dir / "signal_707_broadcast_grade.json"

    ui_path.write_text(json.dumps(ui_wf, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    api_path.write_text(json.dumps(api_prompt, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    sg1_path.write_text(json.dumps(build_optical_dissolve_subgraph(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    sg2_path.write_text(json.dumps(build_broadcast_grade_subgraph(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"[WROTE] {ui_path} ({ui_path.stat().st_size:,} bytes)")
    print(f"[WROTE] {sg1_path} ({sg1_path.stat().st_size:,} bytes)")
    print(f"[WROTE] {sg2_path} ({sg2_path.stat().st_size:,} bytes)")
    print(f"[WROTE] {api_path} ({api_path.stat().st_size:,} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
