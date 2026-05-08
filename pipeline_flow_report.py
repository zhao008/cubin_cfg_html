from __future__ import annotations

from collections import defaultdict, deque
from html import escape
import re


TRACKED_FAMILIES = (
    {
        "key": "ldtm",
        "label": "LDTM.*",
        "pattern": re.compile(r"\bLDTM\.[A-Za-z0-9_]+\b"),
        "accent": "#b86a20",
    },
    {
        "key": "sttm",
        "label": "STTM.*",
        "pattern": re.compile(r"\bSTTM\.[A-Za-z0-9_]+\b"),
        "accent": "#0f766e",
    },
    {
        "key": "utmaldg",
        "label": "UTMALDG.2D",
        "pattern": re.compile(r"\bUTMALDG\.2D\b"),
        "accent": "#2563eb",
    },
    {
        "key": "utmastg",
        "label": "UTMASTG.2D",
        "pattern": re.compile(r"\bUTMASTG\.2D\b"),
        "accent": "#9333ea",
    },
    {
        "key": "utchmma",
        "label": "UTCHMMA",
        "pattern": re.compile(r"\bUTCHMMA\b"),
        "accent": "#cb5f38",
    },
)

TRACKED_BY_KEY = {item["key"]: item for item in TRACKED_FAMILIES}

SYNC_RE = re.compile(
    r"\b(?:SYNCS\.(?:PHASECHK|ARRIVE)[A-Z0-9._]*|FENCE\.VIEW\.ASYNC\.[A-Z]|MEMBAR\.ALL\.CTA|UTCBAR)\b"
)
STS_RE = re.compile(r"\bSTS\.128\b")
PACK_RE = re.compile(r"\b(?:F2FP(?:\.[A-Z0-9_]+)*|PACK(?:\.[A-Z0-9_]+)*)\b")
HMMA_RE = re.compile(r"\bHMMA\b")

SVG_NODE_W = 176
SVG_NODE_H = 52


def build_pipeline_report_html(
    *,
    title: str,
    source_path: str,
    generated_at: str,
    nvdisasm_path: str,
    viewer_path: str | None = None,
    functions: list[dict],
) -> str:
    analysis = [_analyze_function(function) for function in functions]
    function_tabs_html = _build_function_tabs(analysis)
    function_panels_html = "\n".join(
        _render_function_panel(index, function_data) for index, function_data in enumerate(analysis)
    )

    action_html = (
        f'''
          <div class="hero-actions">
            <a href="{escape(viewer_path)}">Back To CFG Viewer</a>
          </div>
        '''
        if viewer_path
        else ""
    )

    return f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{escape(title)} Pipeline Analysis</title>
  <style>
    :root {{
      --bg: #f4efe7;
      --panel: rgba(255, 250, 243, 0.98);
      --panel-2: rgba(240, 230, 215, 0.92);
      --ink: #1f2528;
      --muted: #5e6a70;
      --grid: #d8c8b2;
      --accent: #0f6a73;
      --accent-2: #cb5f38;
      --line: #8ea2ad;
      --line-taken: #cb5f38;
      --line-fallthrough: #0f6a73;
      --line-loop: #9b7d1d;
      --node-fill: #fffdf8;
      --node-stroke: #bda88b;
      --node-related-fill: #eef3fd;
      --node-related-stroke: #4576c8;
      --node-helper-fill: #edf8e8;
      --node-helper-stroke: #5e9b33;
      --node-target-fill: #fff1ec;
      --node-target-stroke: #cb5f38;
      --shadow: 0 12px 32px rgba(37, 33, 28, 0.10);
      --font-ui: "Segoe UI", "Helvetica Neue", Helvetica, Arial, sans-serif;
      --font-code: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace;
    }}

    * {{
      box-sizing: border-box;
    }}

    html, body {{
      margin: 0;
      padding: 0;
      min-height: 100%;
      background:
        radial-gradient(circle at top left, rgba(15, 106, 115, 0.08), transparent 34%),
        radial-gradient(circle at bottom right, rgba(203, 95, 56, 0.10), transparent 28%),
        var(--bg);
      color: var(--ink);
      font-family: var(--font-ui);
    }}

    body {{
      padding: 18px;
    }}

    a {{
      color: inherit;
    }}

    code, pre {{
      font-family: var(--font-code);
    }}

    .shell {{
      max-width: 1600px;
      margin: 0 auto;
      display: grid;
      gap: 16px;
    }}

    .panel {{
      background: var(--panel);
      border: 1px solid rgba(189, 168, 139, 0.58);
      border-radius: 20px;
      box-shadow: var(--shadow);
      overflow: hidden;
    }}

    .hero {{
      padding: 20px 22px;
      background: linear-gradient(180deg, rgba(240, 230, 215, 0.96), rgba(255, 250, 243, 0.92));
      border-bottom: 1px solid rgba(189, 168, 139, 0.50);
    }}

    .hero-head {{
      display: flex;
      gap: 12px;
      justify-content: space-between;
      align-items: flex-start;
      flex-wrap: wrap;
    }}

    .hero h1 {{
      margin: 0;
      font-size: 24px;
      line-height: 1.2;
    }}

    .hero-meta {{
      margin-top: 8px;
      color: var(--muted);
      font-size: 13px;
      line-height: 1.6;
      word-break: break-all;
    }}

    .hero-actions {{
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
    }}

    .hero-actions a {{
      display: inline-flex;
      align-items: center;
      justify-content: center;
      border: 1px solid rgba(15, 106, 115, 0.28);
      border-radius: 999px;
      background: rgba(15, 106, 115, 0.08);
      padding: 9px 14px;
      text-decoration: none;
      transition: background 140ms ease, border-color 140ms ease, transform 140ms ease;
    }}

    .hero-actions a:hover {{
      background: rgba(15, 106, 115, 0.14);
      border-color: rgba(15, 106, 115, 0.46);
      transform: translateY(-1px);
    }}

    .hero-note {{
      margin-top: 14px;
      color: var(--muted);
      font-size: 13px;
      line-height: 1.6;
    }}

    .tabs {{
      padding: 14px 18px;
      display: flex;
      gap: 10px;
      flex-wrap: wrap;
      border-bottom: 1px solid rgba(189, 168, 139, 0.50);
      background: linear-gradient(180deg, rgba(255, 250, 243, 0.92), rgba(255, 253, 248, 0.98));
    }}

    .tab-btn {{
      border: 1px solid rgba(15, 106, 115, 0.28);
      border-radius: 999px;
      background: rgba(15, 106, 115, 0.08);
      color: var(--ink);
      padding: 9px 14px;
      font: inherit;
      cursor: pointer;
    }}

    .tab-btn.active {{
      background: rgba(15, 106, 115, 0.18);
      border-color: rgba(15, 106, 115, 0.56);
      font-weight: 700;
    }}

    .function-panel {{
      display: none;
      padding: 18px;
      gap: 16px;
    }}

    .function-panel.active {{
      display: grid;
    }}

    .function-summary {{
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
      gap: 12px;
    }}

    .summary-card {{
      background: linear-gradient(180deg, rgba(240, 230, 215, 0.76), rgba(255, 250, 243, 0.92));
      border: 1px solid rgba(189, 168, 139, 0.52);
      border-radius: 16px;
      padding: 14px 16px;
    }}

    .summary-card .label {{
      color: var(--muted);
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
    }}

    .summary-card .value {{
      margin-top: 6px;
      font-size: 19px;
      font-weight: 700;
    }}

    .family-section {{
      border: 1px solid rgba(189, 168, 139, 0.50);
      border-radius: 18px;
      overflow: hidden;
      background: rgba(255, 253, 248, 0.9);
    }}

    .family-head {{
      padding: 16px 18px;
      border-bottom: 1px solid rgba(189, 168, 139, 0.42);
      background: linear-gradient(180deg, rgba(240, 230, 215, 0.76), rgba(255, 250, 243, 0.90));
    }}

    .family-title {{
      margin: 0;
      font-size: 18px;
      line-height: 1.2;
    }}

    .family-meta {{
      margin-top: 8px;
      color: var(--muted);
      font-size: 13px;
      line-height: 1.6;
    }}

    .family-body {{
      display: grid;
      gap: 14px;
      padding: 16px;
    }}

    .flow-card {{
      border: 1px solid rgba(189, 168, 139, 0.46);
      border-radius: 18px;
      background: rgba(255, 250, 243, 0.94);
      overflow: hidden;
    }}

    .flow-card-head {{
      padding: 14px 16px;
      border-bottom: 1px solid rgba(189, 168, 139, 0.40);
      background: linear-gradient(180deg, rgba(255, 250, 243, 0.98), rgba(250, 244, 236, 0.96));
    }}

    .flow-card-title {{
      margin: 0;
      font-size: 16px;
      line-height: 1.25;
    }}

    .flow-card-meta {{
      margin-top: 6px;
      color: var(--muted);
      font-size: 13px;
      line-height: 1.5;
    }}

    .flow-card-grid {{
      display: grid;
      grid-template-columns: minmax(420px, 1.2fr) minmax(280px, 0.95fr);
      gap: 16px;
      padding: 16px;
    }}

    .flow-graph-wrap {{
      border: 1px solid rgba(189, 168, 139, 0.44);
      border-radius: 16px;
      background:
        linear-gradient(0deg, rgba(255, 253, 248, 0.98), rgba(255, 250, 243, 0.98)),
        radial-gradient(circle at top left, rgba(15, 106, 115, 0.05), transparent 36%);
      padding: 12px;
      min-height: 280px;
    }}

    .flow-graph-wrap svg {{
      width: 100%;
      height: auto;
      display: block;
    }}

    .flow-summary {{
      display: grid;
      gap: 12px;
      align-content: start;
    }}

    .summary-block {{
      border: 1px solid rgba(189, 168, 139, 0.42);
      border-radius: 14px;
      background: rgba(255, 253, 248, 0.96);
      padding: 12px 14px;
    }}

    .summary-block h4 {{
      margin: 0 0 8px;
      font-size: 13px;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--muted);
    }}

    .summary-code {{
      font-size: 12px;
      line-height: 1.6;
      word-break: break-word;
      white-space: normal;
    }}

    .chip-row {{
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }}

    .chip {{
      display: inline-flex;
      align-items: center;
      gap: 8px;
      border-radius: 999px;
      padding: 6px 10px;
      font-size: 12px;
      border: 1px solid rgba(189, 168, 139, 0.52);
      background: rgba(255, 250, 243, 0.92);
    }}

    .chip strong {{
      font-weight: 700;
    }}

    .chip.target {{
      border-color: rgba(203, 95, 56, 0.42);
      background: rgba(203, 95, 56, 0.10);
    }}

    .chip.helper {{
      border-color: rgba(94, 155, 51, 0.44);
      background: rgba(94, 155, 51, 0.10);
    }}

    .targets-grid {{
      display: grid;
      gap: 12px;
      padding: 0 16px 16px;
    }}

    .target-card {{
      border: 1px solid rgba(189, 168, 139, 0.42);
      border-radius: 14px;
      background: rgba(255, 253, 248, 0.96);
      padding: 12px 14px;
    }}

    .target-head {{
      font-size: 13px;
      line-height: 1.5;
      font-weight: 700;
    }}

    .target-meta {{
      margin-top: 8px;
      display: grid;
      gap: 8px;
      font-size: 12px;
      color: var(--muted);
    }}

    .target-meta code {{
      color: var(--ink);
    }}

    .match-list {{
      margin-top: 10px;
      display: grid;
      gap: 6px;
    }}

    .match-line {{
      border-radius: 12px;
      padding: 8px 10px;
      background: rgba(255, 245, 232, 0.92);
      border: 1px solid rgba(214, 139, 31, 0.34);
      font-size: 12px;
      line-height: 1.5;
      overflow-x: auto;
    }}

    details.flow-blocks {{
      margin: 0 16px 16px;
      border: 1px solid rgba(189, 168, 139, 0.42);
      border-radius: 14px;
      background: rgba(255, 253, 248, 0.96);
      overflow: hidden;
    }}

    details.flow-blocks > summary {{
      cursor: pointer;
      padding: 12px 14px;
      list-style: none;
      font-weight: 700;
      background: rgba(240, 230, 215, 0.46);
    }}

    .block-list {{
      display: grid;
      gap: 10px;
      padding: 12px 14px 14px;
    }}

    .block-item {{
      border: 1px solid rgba(189, 168, 139, 0.36);
      border-radius: 12px;
      overflow: hidden;
      background: rgba(255, 250, 243, 0.92);
    }}

    .block-item summary {{
      cursor: pointer;
      padding: 10px 12px;
      font-size: 13px;
      line-height: 1.5;
      font-weight: 700;
      background: rgba(255, 253, 248, 0.96);
    }}

    .block-tags {{
      color: var(--muted);
      font-weight: 400;
    }}

    .block-code {{
      margin: 0;
      padding: 12px;
      border-top: 1px solid rgba(189, 168, 139, 0.34);
      background: #fffdf8;
      font-size: 12px;
      line-height: 1.55;
      overflow: auto;
    }}

    .empty {{
      padding: 18px;
      color: var(--muted);
      font-size: 14px;
      line-height: 1.6;
    }}

    .graph-edge {{
      fill: none;
      stroke: var(--line);
      stroke-width: 3;
      stroke-linecap: round;
    }}

    .graph-edge.taken {{
      stroke: var(--line-taken);
    }}

    .graph-edge.fallthrough {{
      stroke: var(--line-fallthrough);
    }}

    .graph-edge.loop {{
      stroke: var(--line-loop);
    }}

    .graph-node rect {{
      fill: var(--node-fill);
      stroke: var(--node-stroke);
      stroke-width: 2;
      rx: 14;
      ry: 14;
    }}

    .graph-node.related rect {{
      fill: var(--node-related-fill);
      stroke: var(--node-related-stroke);
    }}

    .graph-node.helper rect {{
      fill: var(--node-helper-fill);
      stroke: var(--node-helper-stroke);
    }}

    .graph-node.target rect {{
      fill: var(--node-target-fill);
      stroke: var(--node-target-stroke);
      stroke-width: 2.5;
    }}

    .graph-node.entry rect {{
      stroke-dasharray: 7 5;
    }}

    .graph-node.exit rect {{
      stroke-width: 3;
    }}

    .graph-node text {{
      fill: var(--ink);
      text-anchor: middle;
      dominant-baseline: middle;
      font-size: 13px;
      font-weight: 700;
    }}

    .graph-node .sub {{
      font-size: 11px;
      font-weight: 500;
      fill: var(--muted);
    }}

    @media (max-width: 1180px) {{
      .flow-card-grid {{
        grid-template-columns: 1fr;
      }}
    }}

    @media (max-width: 720px) {{
      body {{
        padding: 10px;
      }}

      .hero-head {{
        flex-direction: column;
      }}

      .function-panel {{
        padding: 12px;
      }}

      .family-body {{
        padding: 12px;
      }}

      .flow-card-grid {{
        padding: 12px;
      }}

      .targets-grid {{
        padding: 0 12px 12px;
      }}

      details.flow-blocks {{
        margin: 0 12px 12px;
      }}
    }}
  </style>
</head>
<body>
  <div class="shell">
    <section class="panel">
      <div class="hero">
        <div class="hero-head">
          <div>
            <h1>{escape(title)} Pipeline Analysis</h1>
            <div class="hero-meta">
              <strong>Source:</strong> {escape(source_path)}<br>
              <strong>Generated:</strong> {escape(generated_at)}<br>
              <strong>nvdisasm:</strong> {escape(nvdisasm_path)}
            </div>
          </div>
          {action_html}
        </div>
        <div class="hero-note">
          This report groups the tracked instruction families into distinct <code>entry -&gt; target -&gt; exit</code>
          CFG corridors. If the same instruction family appears in different CFG regions, it is listed in separate cards.
        </div>
      </div>
      <div class="tabs" role="tablist" aria-label="Function tabs">
        {function_tabs_html}
      </div>
      {function_panels_html}
    </section>
  </div>
  <script>
    const functionTabs = Array.from(document.querySelectorAll(".tab-btn"));
    const functionPanels = Array.from(document.querySelectorAll(".function-panel"));

    function activateFunction(index) {{
      functionTabs.forEach((button, buttonIndex) => {{
        button.classList.toggle("active", buttonIndex === index);
      }});
      functionPanels.forEach((panel, panelIndex) => {{
        panel.classList.toggle("active", panelIndex === index);
      }});
    }}

    functionTabs.forEach((button, index) => {{
      button.addEventListener("click", () => activateFunction(index));
    }});

    activateFunction(0);
  </script>
</body>
</html>
"""


def _analyze_function(function: dict) -> dict:
    nodes = function.get("nodes", [])
    edges = function.get("edges", [])
    node_lookup = {node["id"]: node for node in nodes}
    node_order = {node["id"]: index for index, node in enumerate(nodes)}
    outgoing = defaultdict(list)
    incoming = defaultdict(list)

    for edge in edges:
        outgoing[edge["source"]].append(edge)
        incoming[edge["target"]].append(edge)

    entry_id = function.get("entry_node_id") or (nodes[0]["id"] if nodes else None)
    exit_ids = _find_exit_node_ids(nodes, outgoing)
    reachable_from_entry = _reachable([entry_id], outgoing, "target") if entry_id else set()
    can_reach_exit = _reachable(exit_ids, incoming, "source") if exit_ids else set()

    family_counts = []
    for family in TRACKED_FAMILIES:
        count = sum(1 for node in nodes if family["pattern"].search(node["code"]))
        family_counts.append({"family": family, "count": count})

    corridor_groups: dict[str, dict] = {}
    for family in TRACKED_FAMILIES:
        matched_nodes = [node for node in nodes if family["pattern"].search(node["code"])]
        for node in matched_nodes:
            node_id = node["id"]
            upstream = _reachable([node_id], incoming, "source") & reachable_from_entry
            downstream = _reachable([node_id], outgoing, "target") & can_reach_exit
            if not upstream:
                upstream = {node_id}
            if not downstream:
                downstream = {node_id}
            flow_set = upstream | downstream
            flow_nodes = [item for item in nodes if item["id"] in flow_set]
            flow_edges = [
                edge
                for edge in edges
                if edge["source"] in flow_set and edge["target"] in flow_set
            ]
            signature = _flow_signature(flow_nodes, flow_edges)
            if signature not in corridor_groups:
                corridor_groups[signature] = {
                    "flow_nodes": flow_nodes,
                    "flow_edges": flow_edges,
                    "target_entries": [],
                }
            corridor_groups[signature]["target_entries"].append(
                {
                    "family": family,
                    "node_id": node_id,
                    "entry_path": _shortest_path(entry_id, {node_id}, outgoing),
                    "exit_path": _shortest_path(node_id, set(exit_ids), outgoing),
                    "matched_lines": _matching_lines(node["code"], family["pattern"]),
                    "reachable_from_entry": node_id in reachable_from_entry,
                    "can_reach_exit": node_id in can_reach_exit,
                }
            )

    corridors = []
    for index, group in enumerate(
        sorted(
            corridor_groups.values(),
            key=lambda item: min(node_order[target["node_id"]] for target in item["target_entries"]),
        ),
        start=1,
    ):
        seen_targets = set()
        target_entries = []
        for item in sorted(
            group["target_entries"],
            key=lambda item: (
                item["family"]["label"],
                node_order[item["node_id"]],
            ),
        ):
            dedupe_key = (item["family"]["key"], item["node_id"])
            if dedupe_key in seen_targets:
                continue
            seen_targets.add(dedupe_key)
            target_entries.append(item)

        target_ids = _ordered_unique([item["node_id"] for item in target_entries])
        flow_node_ids = [node["id"] for node in group["flow_nodes"]]
        tracked_counts = {
            tracked["key"]: sum(
                1 for node in group["flow_nodes"] if tracked["pattern"].search(node["code"])
            )
            for tracked in TRACKED_FAMILIES
        }
        helper_counts = {
            "sync": sum(1 for node in group["flow_nodes"] if SYNC_RE.search(node["code"])),
            "sts": sum(1 for node in group["flow_nodes"] if STS_RE.search(node["code"])),
            "convert": sum(1 for node in group["flow_nodes"] if PACK_RE.search(node["code"])),
            "hmma": sum(1 for node in group["flow_nodes"] if HMMA_RE.search(node["code"])),
        }
        corridors.append(
            {
                "index": index,
                "flow_nodes": group["flow_nodes"],
                "flow_edges": group["flow_edges"],
                "target_entries": target_entries,
                "tracked_counts": tracked_counts,
                "helper_counts": helper_counts,
                "flow_node_ids": flow_node_ids,
                "target_ids": target_ids,
                "svg": _render_flow_svg(
                    svg_id=_safe_slug(f'{function["name"]}-corridor-{index}'),
                    function_name=function["name"],
                    flow_nodes=group["flow_nodes"],
                    flow_edges=group["flow_edges"],
                    target_ids=set(target_ids),
                    entry_id=entry_id,
                    exit_ids=set(exit_ids),
                ),
            }
        )

    return {
        "name": function["name"],
        "entry_id": entry_id,
        "exit_ids": exit_ids,
        "node_count": len(nodes),
        "edge_count": len(edges),
        "family_counts": family_counts,
        "corridors": corridors,
    }


def _find_exit_node_ids(nodes: list[dict], outgoing: dict[str, list[dict]]) -> list[str]:
    exit_ids = []
    for node in nodes:
        node_id = node["id"]
        code = node["code"]
        if not outgoing.get(node_id) or re.search(r"\b(?:EXIT|RET)\b", code):
            exit_ids.append(node_id)
    if not exit_ids and nodes:
        exit_ids.append(nodes[-1]["id"])
    return _ordered_unique(exit_ids)


def _reachable(start_ids: list[str] | set[str], adjacency: dict[str, list[dict]], key: str) -> set[str]:
    queue = deque([item for item in start_ids if item])
    visited = set(queue)
    while queue:
        node_id = queue.popleft()
        for edge in adjacency.get(node_id, []):
            next_id = edge[key]
            if next_id in visited:
                continue
            visited.add(next_id)
            queue.append(next_id)
    return visited


def _shortest_path(
    start_id: str | None, goal_ids: set[str], outgoing: dict[str, list[dict]]
) -> list[str]:
    if not start_id or not goal_ids:
        return []
    if start_id in goal_ids:
        return [start_id]
    queue = deque([[start_id]])
    visited = {start_id}
    while queue:
        path = queue.popleft()
        current = path[-1]
        for edge in outgoing.get(current, []):
            target = edge["target"]
            if target in visited:
                continue
            next_path = [*path, target]
            if target in goal_ids:
                return next_path
            visited.add(target)
            queue.append(next_path)
    return []


def _matching_lines(code: str, pattern: re.Pattern[str]) -> list[str]:
    return [line for line in code.splitlines() if pattern.search(line)]


def _flow_signature(flow_nodes: list[dict], flow_edges: list[dict]) -> str:
    node_part = ",".join(node["id"] for node in flow_nodes)
    edge_part = ",".join(
        f'{edge["source"]}->{edge["target"]}:{edge["role"]}' for edge in flow_edges
    )
    return f"{node_part}||{edge_part}"


def _node_tags(node: dict) -> list[str]:
    tags = []
    for family in TRACKED_FAMILIES:
        if family["pattern"].search(node["code"]):
            tags.append(family["label"])
    if SYNC_RE.search(node["code"]):
        tags.append("sync")
    if STS_RE.search(node["code"]):
        tags.append("STS.128")
    if PACK_RE.search(node["code"]):
        tags.append("F2FP/PACK")
    if HMMA_RE.search(node["code"]):
        tags.append("HMMA")
    return tags


def _render_function_panel(index: int, function_data: dict) -> str:
    summary_cards = [
        _summary_card("Entry", function_data["entry_id"] or "n/a"),
        _summary_card("Exits", ", ".join(function_data["exit_ids"]) or "n/a"),
        _summary_card("Nodes", str(function_data["node_count"])),
        _summary_card("Edges", str(function_data["edge_count"])),
        _summary_card("Distinct Flows", str(len(function_data["corridors"]))),
    ]
    summary_cards.extend(
        _summary_card(item["family"]["label"], str(item["count"]))
        for item in function_data["family_counts"]
    )

    if not function_data["corridors"]:
        body = '<div class="empty">No tracked instruction family was found in this function.</div>'
    else:
        body = _render_corridor_section(function_data["corridors"])

    active = " active" if index == 0 else ""
    return f"""
      <section class="function-panel{active}" data-function-panel="{index}">
        <div class="function-summary">
          {''.join(summary_cards)}
        </div>
        {body}
      </section>
    """


def _summary_card(label: str, value: str) -> str:
    return f"""
      <div class="summary-card">
        <div class="label">{escape(label)}</div>
        <div class="value">{escape(value)}</div>
      </div>
    """


def _render_corridor_section(corridors: list[dict]) -> str:
    meta = (
        f'{len(corridors)} distinct entry-to-exit corridor(s) after deduplicating repeated flow slices across tracked families.'
    )
    cards = "\n".join(_render_corridor_card(group) for group in corridors)
    return f"""
      <section class="family-section">
        <div class="family-head">
          <h2 class="family-title">Unified Distinct CFG Flows</h2>
          <div class="family-meta">{escape(meta)}</div>
        </div>
        <div class="family-body">
          {cards}
        </div>
      </section>
    """


def _render_corridor_card(group: dict) -> str:
    target_chips = _render_chip_row(
        [
            {"label": TRACKED_BY_KEY[key]["label"], "count": count, "kind": "target"}
            for key, count in group["tracked_counts"].items()
            if count
        ]
    )
    helper_chips = _render_chip_row(
        [
            {"label": label, "count": count, "kind": "helper"}
            for label, count in (
                ("sync", group["helper_counts"]["sync"]),
                ("STS.128", group["helper_counts"]["sts"]),
                ("F2FP/PACK", group["helper_counts"]["convert"]),
                ("HMMA", group["helper_counts"]["hmma"]),
            )
            if count
        ]
    )
    target_cards = "\n".join(_render_target_card(item) for item in group["target_entries"])
    block_items = "\n".join(_render_block_item(node, set(group["target_ids"])) for node in group["flow_nodes"])

    return f"""
      <article class="flow-card">
        <div class="flow-card-head">
          <h3 class="flow-card-title">Distinct CFG Flow {group["index"]}</h3>
          <div class="flow-card-meta">
            target blocks: {escape(', '.join(group["target_ids"]))} · flow nodes: {len(group["flow_nodes"])} · flow edges: {len(group["flow_edges"])}
          </div>
        </div>
        <div class="flow-card-grid">
          <div class="flow-graph-wrap">
            {group["svg"]}
          </div>
          <div class="flow-summary">
            <div class="summary-block">
              <h4>Tracked Families On This Flow</h4>
              {target_chips}
            </div>
            <div class="summary-block">
              <h4>Helper Context On This Flow</h4>
              {helper_chips or '<div class="summary-code">none</div>'}
            </div>
            <div class="summary-block">
              <h4>Flow Blocks</h4>
              <div class="summary-code">{escape(' -> '.join(group["flow_node_ids"]))}</div>
            </div>
          </div>
        </div>
        <div class="targets-grid">
          {target_cards}
        </div>
        <details class="flow-blocks">
          <summary>Show all blocks on this flow ({len(group["flow_nodes"])})</summary>
          <div class="block-list">
            {block_items}
          </div>
        </details>
      </article>
    """


def _render_chip_row(items: list[dict]) -> str:
    if not items:
        return ""
    chips = []
    for item in items:
        kind = item["kind"]
        chips.append(
            f'<span class="chip {escape(kind)}"><strong>{escape(item["label"])}</strong>{item["count"]} block(s)</span>'
        )
    return f'<div class="chip-row">{"".join(chips)}</div>'


def _render_target_card(target: dict) -> str:
    entry_path = " -> ".join(target["entry_path"]) if target["entry_path"] else "no entry path"
    exit_path = " -> ".join(target["exit_path"]) if target["exit_path"] else "no exit path"
    reach_bits = []
    if not target["reachable_from_entry"]:
        reach_bits.append("not reachable from entry")
    if not target["can_reach_exit"]:
        reach_bits.append("cannot reach exit")
    reach_text = ", ".join(reach_bits)
    status_html = (
        f"<div><strong>Status:</strong> {escape(reach_text)}</div>"
        if reach_text
        else ""
    )

    if target["matched_lines"]:
        match_html = "".join(
            f'<div class="match-line"><code>{escape(line)}</code></div>'
            for line in target["matched_lines"]
        )
    else:
        match_html = '<div class="match-line"><code>matching line preview unavailable</code></div>'

    return f"""
      <div class="target-card">
        <div class="target-head"><code>{escape(target["node_id"])}</code> · {escape(target["family"]["label"])} target block</div>
        <div class="target-meta">
          {status_html}
          <div><strong>Entry path example:</strong> <code>{escape(entry_path)}</code></div>
          <div><strong>Exit path example:</strong> <code>{escape(exit_path)}</code></div>
        </div>
        <div class="match-list">
          {match_html}
        </div>
      </div>
    """


def _render_block_item(node: dict, target_ids: set[str]) -> str:
    tags = _node_tags(node)
    tag_text = ", ".join(tags) if tags else "other"
    target_suffix = " · target" if node["id"] in target_ids else ""
    return f"""
      <details class="block-item">
        <summary><code>{escape(node["id"])}</code>{escape(target_suffix)} <span class="block-tags">({escape(tag_text)})</span></summary>
        <pre class="block-code">{escape(node["code"])}</pre>
      </details>
    """


def _render_flow_svg(
    *,
    svg_id: str,
    function_name: str,
    flow_nodes: list[dict],
    flow_edges: list[dict],
    target_ids: set[str],
    entry_id: str | None,
    exit_ids: set[str],
) -> str:
    min_x = min(node["layout"]["x"] for node in flow_nodes) - 130
    max_x = max(node["layout"]["x"] for node in flow_nodes) + 130
    min_y = min(node["layout"]["y"] for node in flow_nodes) - 90
    max_y = max(node["layout"]["y"] for node in flow_nodes) + 90
    width = max_x - min_x
    height = max_y - min_y

    edge_html = []
    node_lookup = {node["id"]: node for node in flow_nodes}
    for edge in flow_edges:
        source = node_lookup[edge["source"]]["layout"]
        target = node_lookup[edge["target"]]["layout"]
        role = edge.get("role", "default")
        if edge["source"] == edge["target"]:
            x = source["x"]
            y = source["y"] - (SVG_NODE_H / 2)
            path = f"M {x + 34} {y - 2} C {x + 88} {y - 66}, {x - 88} {y - 66}, {x - 34} {y - 2}"
        else:
            path = f"M {source['x']} {source['y']} L {target['x']} {target['y']}"
        marker_id = f"{svg_id}-arrow-{role}"
        if role not in {"taken", "fallthrough", "loop"}:
            marker_id = f"{svg_id}-arrow-default"
        edge_html.append(
            f'<path class="graph-edge {escape(role)}" d="{path}" marker-end="url(#{marker_id})"></path>'
        )

    node_html = []
    for node in flow_nodes:
        node_id = node["id"]
        layout = node["layout"]
        classes = ["graph-node"]
        if node_id in target_ids:
            classes.append("target")
        elif any(spec["pattern"].search(node["code"]) for spec in TRACKED_FAMILIES):
            classes.append("related")
        elif SYNC_RE.search(node["code"]) or STS_RE.search(node["code"]) or PACK_RE.search(node["code"]) or HMMA_RE.search(node["code"]):
            classes.append("helper")
        if node_id == entry_id:
            classes.append("entry")
        if node_id in exit_ids:
            classes.append("exit")
        tags = _node_tags(node)
        subtitle = ", ".join(tags[:2]) if tags else function_name
        node_html.append(
            f'''
            <g class="{" ".join(classes)}" transform="translate({layout["x"]},{layout["y"]})">
              <title>{escape(node_id)}{' | ' + escape(", ".join(tags)) if tags else ''}</title>
              <rect x="-{SVG_NODE_W / 2:.1f}" y="-{SVG_NODE_H / 2:.1f}" width="{SVG_NODE_W}" height="{SVG_NODE_H}"></rect>
              <text y="-6">{escape(node_id)}</text>
              <text class="sub" y="12">{escape(subtitle)}</text>
            </g>
            '''
        )

    return f"""
      <svg viewBox="{min_x} {min_y} {width} {height}" aria-label="Pipeline flow graph">
        <defs>
          <marker id="{svg_id}-arrow-default" markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto">
            <path d="M 0 0 L 12 6 L 0 12 z" fill="var(--line)"></path>
          </marker>
          <marker id="{svg_id}-arrow-taken" markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto">
            <path d="M 0 0 L 12 6 L 0 12 z" fill="var(--line-taken)"></path>
          </marker>
          <marker id="{svg_id}-arrow-fallthrough" markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto">
            <path d="M 0 0 L 12 6 L 0 12 z" fill="var(--line-fallthrough)"></path>
          </marker>
          <marker id="{svg_id}-arrow-loop" markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto">
            <path d="M 0 0 L 12 6 L 0 12 z" fill="var(--line-loop)"></path>
          </marker>
        </defs>
        {''.join(edge_html)}
        {''.join(node_html)}
      </svg>
    """


def _build_function_tabs(functions: list[dict]) -> str:
    buttons = []
    for index, function_data in enumerate(functions):
        active = " active" if index == 0 else ""
        buttons.append(
            f'<button class="tab-btn{active}" type="button" data-function-tab="{index}">{escape(function_data["name"])}</button>'
        )
    return "".join(buttons)


def _ordered_unique(items: list[str]) -> list[str]:
    seen = set()
    ordered = []
    for item in items:
        if item in seen:
            continue
        seen.add(item)
        ordered.append(item)
    return ordered


def _safe_slug(text: str) -> str:
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "-", text).strip("-").lower()
    return slug or "flow"
