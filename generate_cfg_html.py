#!/usr/bin/env python3

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections import defaultdict, deque
from pathlib import Path

from pipeline_flow_report import build_pipeline_report_html


CLUSTER_RE = re.compile(r'^subgraph "cluster_(.+)" \{$')
NODE_ID_RE = re.compile(r'^"([^"]+)"$')
EDGE_RE = re.compile(
    r'^"([^"]+)":([^ ]+) -> "([^"]+)":([^ ]+) \[style=([^\]]+)\];$'
)
LABEL_RE = re.compile(r'^\[label="(.*)"\]\s*;?\s*$')
OFFSET_RE = re.compile(r"^[0-9a-fA-F]+:")


HTML_TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>__TITLE__</title>
  <style>
	    :root {
	      --bg: #f4efe7;
	      --panel: #fffaf3;
      --panel-2: #f0e6d7;
      --ink: #1f2528;
      --muted: #5e6a70;
      --grid: #d8c8b2;
      --accent: #0f6a73;
      --accent-2: #cb5f38;
      --edge: #8ea2ad;
      --edge-active: #cb5f38;
	      --node: #fffdf8;
	      --node-stroke: #bda88b;
	      --node-active: #0f6a73;
	      --node-selected-fill: #fff4e7;
	      --node-selected-stroke: #cb5f38;
	      --node-pred-fill: #fff1ec;
	      --node-pred-stroke: #cb5f38;
	      --node-succ-fill: #edf8f7;
	      --node-succ-stroke: #0f6a73;
	      --node-both-fill: #f3f0fb;
	      --node-both-stroke: #7d6aa8;
	      --node-search-fill: #fff6c9;
	      --node-search-stroke: #c79a1b;
	      --node-search-active-fill: #ffe6b0;
	      --node-search-active-stroke: #c76c1a;
	      --pin-0-fill: #fff1d8;
	      --pin-0-stroke: #d68b1f;
	      --pin-0-line: #d68b1f;
	      --pin-1-fill: #e7f7f4;
	      --pin-1-stroke: #1f8f82;
	      --pin-1-line: #1f8f82;
	      --pin-2-fill: #f2ebfb;
	      --pin-2-stroke: #7e57c2;
	      --pin-2-line: #7e57c2;
	      --pin-3-fill: #fde8ee;
	      --pin-3-stroke: #c74d75;
	      --pin-3-line: #c74d75;
	      --pin-4-fill: #eef3fd;
	      --pin-4-stroke: #4576c8;
	      --pin-4-line: #4576c8;
	      --pin-5-fill: #edf8e8;
	      --pin-5-stroke: #5e9b33;
	      --pin-5-line: #5e9b33;
	      --path-fill: #eef0ff;
	      --path-stroke: #5a55c8;
	      --path-line: #5a55c8;
	      --block-pin-outline: #1f2528;
	      --block-pin-box: #fffdf8;
	      --block-pin-check: #0f6a73;
	      --taken: #cb5f38;
	      --fallthrough: #0f6a73;
	      --loop: #9b7d1d;
      --shadow: 0 12px 32px rgba(37, 33, 28, 0.10);
      --font-ui: "Segoe UI", "Helvetica Neue", Helvetica, Arial, sans-serif;
      --font-code: "SFMono-Regular", Consolas, "Liberation Mono", Menlo, monospace;
    }

    * {
      box-sizing: border-box;
    }

    html, body {
      margin: 0;
      padding: 0;
      height: 100%;
      background:
        radial-gradient(circle at top left, rgba(15, 106, 115, 0.08), transparent 34%),
        radial-gradient(circle at bottom right, rgba(203, 95, 56, 0.10), transparent 28%),
        var(--bg);
      color: var(--ink);
      font-family: var(--font-ui);
    }

    body {
      display: grid;
      grid-template-columns: minmax(480px, 1.7fr) minmax(340px, 0.95fr);
      gap: 16px;
      padding: 16px;
    }

    body.analysis-open {
      overflow: hidden;
    }

    .panel {
      min-height: 0;
      background: linear-gradient(180deg, rgba(255, 250, 243, 0.96), rgba(255, 253, 248, 0.98));
      border: 1px solid rgba(189, 168, 139, 0.58);
      border-radius: 18px;
      box-shadow: var(--shadow);
      overflow: hidden;
    }

    .left {
      display: grid;
      grid-template-rows: auto auto 1fr;
    }

	    .right {
	      display: grid;
	      grid-template-rows: auto auto auto 1fr auto;
	      min-height: 0;
	    }

    .bar {
      padding: 16px 18px;
      border-bottom: 1px solid rgba(189, 168, 139, 0.50);
      background: linear-gradient(180deg, rgba(240, 230, 215, 0.92), rgba(255, 250, 243, 0.85));
    }

    .title {
      margin: 0;
      font-size: 20px;
      line-height: 1.2;
      letter-spacing: 0.01em;
    }

    .meta {
      margin-top: 6px;
      color: var(--muted);
      font-size: 13px;
      line-height: 1.5;
      word-break: break-all;
    }

    .toolbar {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
    }

    .toolbar input {
      min-width: 220px;
      padding: 10px 12px;
      border: 1px solid rgba(189, 168, 139, 0.75);
      border-radius: 12px;
      background: rgba(255, 253, 248, 0.96);
      color: var(--ink);
      font: inherit;
    }

    .toolbar button,
    .fn-tabs button {
      border: 1px solid rgba(15, 106, 115, 0.28);
      border-radius: 999px;
      background: rgba(15, 106, 115, 0.08);
      color: var(--ink);
      padding: 8px 12px;
      font: inherit;
      cursor: pointer;
      transition: background 140ms ease, border-color 140ms ease, transform 140ms ease;
    }

	    .toolbar button:hover,
	    .fn-tabs button:hover {
	      background: rgba(15, 106, 115, 0.14);
	      border-color: rgba(15, 106, 115, 0.46);
	      transform: translateY(-1px);
	    }

	    .toolbar button:disabled,
	    .fn-tabs button:disabled {
	      opacity: 0.50;
	      cursor: not-allowed;
	      transform: none;
	    }

	    .search-toggle {
	      display: inline-flex;
	      align-items: center;
	      gap: 6px;
	      color: var(--muted);
	      font-size: 13px;
	      white-space: nowrap;
	    }

	    .search-toggle input {
	      margin: 0;
	      accent-color: var(--accent);
	    }

	    .mode-select {
	      padding: 8px 10px;
	      border: 1px solid rgba(189, 168, 139, 0.75);
	      border-radius: 12px;
	      background: rgba(255, 253, 248, 0.96);
	      color: var(--ink);
	      font: inherit;
	    }

	    .pin-button {
	      border: 1px solid rgba(199, 154, 27, 0.42);
	      border-radius: 999px;
	      background: rgba(199, 154, 27, 0.08);
	      color: var(--ink);
	      padding: 6px 10px;
	      font: inherit;
	      font-size: 12px;
	      cursor: pointer;
	      transition: background 140ms ease, border-color 140ms ease, transform 140ms ease;
	    }

	    .pin-button:hover {
	      background: rgba(199, 154, 27, 0.14);
	      border-color: rgba(199, 154, 27, 0.64);
	      transform: translateY(-1px);
	    }

	    .pin-button.active {
	      background: rgba(199, 108, 26, 0.18);
	      border-color: rgba(199, 108, 26, 0.72);
	    }

	    .search-pins {
	      display: flex;
	      flex-wrap: wrap;
	      gap: 8px;
	      padding: 8px 18px 0;
	    }

	    .search-pin-chip {
	      display: inline-flex;
	      align-items: center;
	      gap: 8px;
	      border: 1px solid rgba(199, 108, 26, 0.48);
	      border-radius: 999px;
	      background: rgba(199, 108, 26, 0.12);
	      color: var(--ink);
	      padding: 6px 8px 6px 12px;
	      font-size: 12px;
	    }

	    .search-pin-chip.pin-0 {
	      border-color: var(--pin-0-stroke);
	      background: color-mix(in srgb, var(--pin-0-fill) 88%, white);
	    }

	    .search-pin-chip.pin-1 {
	      border-color: var(--pin-1-stroke);
	      background: color-mix(in srgb, var(--pin-1-fill) 88%, white);
	    }

	    .search-pin-chip.pin-2 {
	      border-color: var(--pin-2-stroke);
	      background: color-mix(in srgb, var(--pin-2-fill) 88%, white);
	    }

	    .search-pin-chip.pin-3 {
	      border-color: var(--pin-3-stroke);
	      background: color-mix(in srgb, var(--pin-3-fill) 88%, white);
	    }

	    .search-pin-chip.pin-4 {
	      border-color: var(--pin-4-stroke);
	      background: color-mix(in srgb, var(--pin-4-fill) 88%, white);
	    }

	    .search-pin-chip.pin-5 {
	      border-color: var(--pin-5-stroke);
	      background: color-mix(in srgb, var(--pin-5-fill) 88%, white);
	    }

	    .search-pin-label {
	      white-space: nowrap;
	    }

	    .search-pin-remove {
	      border: none;
	      border-radius: 999px;
	      background: rgba(199, 108, 26, 0.22);
	      color: var(--ink);
	      width: 22px;
	      height: 22px;
	      font: inherit;
	      line-height: 1;
	      cursor: pointer;
	      transition: background 140ms ease, transform 140ms ease;
	    }

	    .search-pin-remove:hover {
	      background: rgba(199, 108, 26, 0.34);
	      transform: scale(1.05);
	    }

    .fn-tabs {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
    }

    .fn-tabs button.active {
      background: var(--accent);
      color: #fff;
      border-color: var(--accent);
    }

    .graph-wrap {
      position: relative;
      min-height: 0;
      background:
        linear-gradient(0deg, rgba(216, 200, 178, 0.16), rgba(216, 200, 178, 0.16)),
        linear-gradient(90deg, rgba(216, 200, 178, 0.16), rgba(216, 200, 178, 0.16)),
        linear-gradient(180deg, rgba(255, 251, 244, 0.98), rgba(248, 241, 231, 0.98));
      background-size: 32px 32px, 32px 32px, 100% 100%;
      background-position: 0 0, 0 0, 0 0;
    }

    svg {
      width: 100%;
      height: 100%;
      display: block;
      cursor: grab;
      user-select: none;
    }

    svg.dragging {
      cursor: grabbing;
    }

    .stats {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
      padding: 14px 18px;
    }

    .stat {
      border: 1px solid rgba(189, 168, 139, 0.54);
      border-radius: 14px;
      background: rgba(255, 252, 246, 0.96);
      padding: 12px;
    }

    .stat .label {
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.08em;
      color: var(--muted);
    }

    .stat .value {
      margin-top: 6px;
      font-size: 18px;
      font-weight: 650;
    }

    .detail-head {
      padding: 14px 18px 0;
    }

    .detail-title {
      margin: 0;
      font-size: 18px;
    }

	    .detail-meta {
	      margin: 6px 0 0;
	      color: var(--muted);
	      font-size: 13px;
	      line-height: 1.5;
	    }

	    .right-tab-bar {
	      display: flex;
	      gap: 8px;
	      padding: 0 18px 12px;
	      border-bottom: 1px solid rgba(189, 168, 139, 0.50);
	    }

	    .right-tab-btn {
	      border: 1px solid rgba(15, 106, 115, 0.28);
	      border-radius: 999px;
	      background: rgba(15, 106, 115, 0.08);
	      color: var(--ink);
	      padding: 8px 12px;
	      font: inherit;
	      cursor: pointer;
	      transition: background 140ms ease, border-color 140ms ease, transform 140ms ease;
	    }

	    .right-tab-btn:hover {
	      background: rgba(15, 106, 115, 0.14);
	      border-color: rgba(15, 106, 115, 0.46);
	      transform: translateY(-1px);
	    }

	    .right-tab-btn.active {
	      background: var(--accent);
	      color: #fff;
	      border-color: var(--accent);
	    }

	    .right-content {
	      min-height: 0;
	      overflow: hidden;
	      display: grid;
	    }

	    .tab-pane {
	      display: none;
	      min-height: 0;
	      height: 100%;
	    }

	    .tab-pane.active {
	      display: grid;
	    }

	    .inspect-pane {
	      align-content: start;
	      overflow: auto;
	      padding-bottom: 14px;
	    }

	    .code-pane {
	      min-height: 0;
	      padding: 12px 18px 18px;
	    }

	    .code-pane pre {
	      margin: 0;
	      height: 100%;
	    }

	    .detail-links {
	      display: grid;
	      gap: 10px;
	      padding: 12px 18px 4px;
	    }

	    .search-panel {
	      display: grid;
	      gap: 10px;
	      padding: 10px 18px 0;
	    }

	    .search-panel-head {
	      display: grid;
	      gap: 4px;
	    }

	    .search-panel-title {
	      font-size: 11px;
	      text-transform: uppercase;
	      letter-spacing: 0.08em;
	      color: var(--muted);
	    }

	    .search-panel-summary {
	      font-size: 13px;
	      color: var(--ink);
	      line-height: 1.45;
	    }

	    .search-results {
	      max-height: 176px;
	      overflow: auto;
	      display: grid;
	      gap: 8px;
	      padding-right: 4px;
	    }

	    .search-result {
	      border: 1px solid rgba(189, 168, 139, 0.54);
	      border-radius: 14px;
	      background: rgba(255, 252, 246, 0.96);
	      color: var(--ink);
	      padding: 10px 12px;
	      text-align: left;
	      font: inherit;
	      cursor: pointer;
	      transition: background 140ms ease, border-color 140ms ease, transform 140ms ease;
	    }

	    .search-result:hover {
	      background: rgba(255, 246, 231, 0.98);
	      border-color: rgba(199, 154, 27, 0.64);
	      transform: translateY(-1px);
	    }

	    .search-result.active {
	      background: rgba(255, 230, 176, 0.72);
	      border-color: rgba(199, 108, 26, 0.74);
	      box-shadow: inset 0 0 0 1px rgba(199, 108, 26, 0.18);
	    }

	    .search-result-meta {
	      display: block;
	      font-size: 11px;
	      text-transform: uppercase;
	      letter-spacing: 0.06em;
	      color: var(--muted);
	    }

	    .search-result-snippet {
	      display: block;
	      margin-top: 5px;
	      font-family: var(--font-code);
	      font-size: 12px;
	      line-height: 1.5;
	      white-space: pre-wrap;
	      word-break: break-word;
	    }

	    .search-empty {
	      border: 1px dashed rgba(189, 168, 139, 0.54);
	      border-radius: 14px;
	      background: rgba(255, 252, 246, 0.78);
	      color: var(--muted);
	      padding: 12px;
	      font-size: 13px;
	      line-height: 1.5;
	    }

	    .path-panel {
	      display: grid;
	      gap: 10px;
	      padding: 8px 18px 0;
	    }

	    .path-panel-title {
	      font-size: 11px;
	      text-transform: uppercase;
	      letter-spacing: 0.08em;
	      color: var(--muted);
	    }

	    .path-panel-summary {
	      font-size: 13px;
	      color: var(--ink);
	      line-height: 1.45;
	    }

	    .path-results {
	      display: grid;
	      gap: 8px;
	      max-height: 176px;
	      overflow: auto;
	      padding-right: 4px;
	    }

	    .path-controls {
	      display: flex;
	      flex-wrap: wrap;
	      gap: 8px;
	    }

	    .path-endpoints {
	      display: grid;
	      gap: 8px;
	    }

	    .path-swap {
	      display: flex;
	      justify-content: center;
	    }

	    .path-swap button {
	      border: 1px solid rgba(90, 85, 200, 0.28);
	      border-radius: 999px;
	      background: rgba(90, 85, 200, 0.08);
	      color: var(--ink);
	      padding: 7px 12px;
	      font: inherit;
	      font-size: 12px;
	      cursor: pointer;
	      transition: background 140ms ease, border-color 140ms ease, transform 140ms ease;
	    }

	    .path-swap button:hover {
	      background: rgba(90, 85, 200, 0.14);
	      border-color: rgba(90, 85, 200, 0.52);
	      transform: translateY(-1px);
	    }

	    .path-endpoint select {
	      margin-top: 6px;
	      width: 100%;
	    }

	    .path-endpoint {
	      border: 1px solid rgba(90, 85, 200, 0.24);
	      border-radius: 12px;
	      background: rgba(255, 252, 246, 0.96);
	      padding: 8px 10px;
	      font-size: 12px;
	      line-height: 1.45;
	    }

	    .path-endpoint strong {
	      display: inline-block;
	      margin-right: 6px;
	      color: var(--muted);
	      text-transform: uppercase;
	      letter-spacing: 0.06em;
	      font-size: 11px;
	    }

	    .path-result {
	      border: 1px solid rgba(90, 85, 200, 0.34);
	      border-radius: 14px;
	      background: color-mix(in srgb, var(--path-fill) 86%, white);
	      color: var(--ink);
	      padding: 10px 12px;
	      text-align: left;
	      font: inherit;
	      cursor: pointer;
	      transition: background 140ms ease, border-color 140ms ease, transform 140ms ease;
	    }

	    .path-result:hover {
	      background: color-mix(in srgb, var(--path-fill) 94%, white);
	      border-color: rgba(90, 85, 200, 0.58);
	      transform: translateY(-1px);
	    }

	    .path-result.active {
	      border-color: rgba(90, 85, 200, 0.78);
	      box-shadow: inset 0 0 0 1px rgba(90, 85, 200, 0.22);
	    }

	    .path-result-meta {
	      display: block;
	      font-size: 11px;
	      text-transform: uppercase;
	      letter-spacing: 0.06em;
	      color: var(--muted);
	    }

	    .path-result-body {
	      display: block;
	      margin-top: 6px;
	      font-family: var(--font-code);
	      font-size: 12px;
	      line-height: 1.5;
	      white-space: pre-wrap;
	      word-break: break-word;
	    }

	    .search-hit-text {
	      background: rgba(255, 219, 111, 0.55);
	      border-radius: 4px;
	      padding: 0 2px;
	    }

	    .detail-link-group {
	      border: 1px solid rgba(189, 168, 139, 0.54);
	      border-radius: 14px;
	      background: rgba(255, 252, 246, 0.96);
	      padding: 10px 12px;
	    }

	    .detail-link-title {
	      margin: 0 0 8px;
	      font-size: 11px;
	      text-transform: uppercase;
	      letter-spacing: 0.08em;
	      color: var(--muted);
	    }

	    .detail-link-list {
	      display: flex;
	      flex-wrap: wrap;
	      gap: 8px;
	    }

	    .detail-link {
	      border: 1px solid rgba(15, 106, 115, 0.26);
	      border-radius: 999px;
	      background: rgba(15, 106, 115, 0.08);
	      color: var(--ink);
	      padding: 6px 10px;
	      font: inherit;
	      font-size: 12px;
	      cursor: pointer;
	      transition: background 140ms ease, border-color 140ms ease, transform 140ms ease;
	    }

	    .detail-link:hover {
	      background: rgba(15, 106, 115, 0.14);
	      border-color: rgba(15, 106, 115, 0.46);
	      transform: translateY(-1px);
	    }

	    .detail-link.empty {
	      cursor: default;
	      border-style: dashed;
	      background: rgba(94, 106, 112, 0.06);
	      border-color: rgba(94, 106, 112, 0.22);
	      color: var(--muted);
	    }

	    pre {
	      margin: 14px 18px 18px;
	      padding: 16px;
      min-height: 0;
      overflow: auto;
      border-radius: 16px;
      border: 1px solid rgba(189, 168, 139, 0.54);
      background: #191e22;
      color: #edf3f7;
      font-family: var(--font-code);
      font-size: 12.5px;
      line-height: 1.55;
	      white-space: pre-wrap;
	      word-break: break-word;
	    }

	    .code-line {
	      display: block;
	      border-radius: 8px;
	      padding: 1px 6px;
	      margin: 0 -6px;
	    }

	    .code-line-label {
	      color: #a8d8c8;
	    }

	    .code-line-branch {
	      background: rgba(203, 95, 56, 0.14);
	      color: #fff4ed;
	    }

	    .code-line-search {
	      box-shadow: inset 0 0 0 1px rgba(199, 154, 27, 0.28);
	      background: rgba(255, 244, 201, 0.10);
	    }

	    .code-line-search-active {
	      background: rgba(255, 230, 176, 0.18);
	      box-shadow: inset 0 0 0 1px rgba(199, 108, 26, 0.42);
	    }

	    .code-line-pin-0 {
	      box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--pin-0-line) 45%, white);
	      background: color-mix(in srgb, var(--pin-0-fill) 34%, transparent);
	    }

	    .code-line-pin-1 {
	      box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--pin-1-line) 45%, white);
	      background: color-mix(in srgb, var(--pin-1-fill) 34%, transparent);
	    }

	    .code-line-pin-2 {
	      box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--pin-2-line) 45%, white);
	      background: color-mix(in srgb, var(--pin-2-fill) 34%, transparent);
	    }

	    .code-line-pin-3 {
	      box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--pin-3-line) 45%, white);
	      background: color-mix(in srgb, var(--pin-3-fill) 34%, transparent);
	    }

	    .code-line-pin-4 {
	      box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--pin-4-line) 45%, white);
	      background: color-mix(in srgb, var(--pin-4-fill) 34%, transparent);
	    }

	    .code-line-pin-5 {
	      box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--pin-5-line) 45%, white);
	      background: color-mix(in srgb, var(--pin-5-fill) 34%, transparent);
	    }

	    .code-line-path {
	      box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--path-line) 48%, white);
	      background: color-mix(in srgb, var(--path-fill) 42%, transparent);
	    }

	    .code-offset {
	      color: #8cb6c6;
	      margin-right: 10px;
	    }

	    .code-op {
	      color: #ffd199;
	      font-weight: 700;
	    }

	    .code-target {
	      color: #f3b7a3;
	    }

    .legend {
      display: flex;
      flex-wrap: wrap;
      gap: 10px 14px;
      padding: 12px 18px 16px;
      color: var(--muted);
      font-size: 12px;
    }

    .legend span {
      display: inline-flex;
      align-items: center;
      gap: 8px;
    }

    .swatch {
      width: 18px;
      height: 3px;
      border-radius: 999px;
      background: var(--edge);
    }

    .swatch.taken {
      background: var(--taken);
    }

    .swatch.fallthrough {
      background: var(--fallthrough);
    }

    .swatch.loop {
      background: var(--loop);
    }

    .node-label-id {
      font-size: 13px;
      font-weight: 700;
    }

	    .node-label-sub {
	      font-size: 11px;
	      fill: #5e6a70;
	    }

	    .node-muted {
	      opacity: 0.42;
	    }

	    .node-pin-toggle {
	      cursor: pointer;
	    }

    .footer-note {
      padding: 0 18px 16px;
      color: var(--muted);
      font-size: 12px;
      line-height: 1.5;
    }

    .analysis-overlay {
      position: fixed;
      inset: 0;
      z-index: 40;
      display: none;
      padding: 16px;
      background: rgba(31, 37, 40, 0.32);
      backdrop-filter: blur(4px);
    }

    .analysis-overlay.active {
      display: block;
    }

    .analysis-overlay-shell {
      height: 100%;
      background: linear-gradient(180deg, rgba(255, 250, 243, 0.98), rgba(255, 253, 248, 0.98));
      border: 1px solid rgba(189, 168, 139, 0.58);
      border-radius: 20px;
      box-shadow: var(--shadow);
      overflow: hidden;
      display: grid;
      grid-template-rows: auto 1fr;
    }

    .analysis-overlay-bar {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      padding: 14px 18px;
      border-bottom: 1px solid rgba(189, 168, 139, 0.50);
      background: linear-gradient(180deg, rgba(240, 230, 215, 0.92), rgba(255, 250, 243, 0.85));
    }

    .analysis-overlay-title {
      font-size: 18px;
      font-weight: 700;
      line-height: 1.2;
    }

    .analysis-overlay-meta {
      color: var(--muted);
      font-size: 12px;
      line-height: 1.5;
    }

    .analysis-overlay-frame {
      width: 100%;
      height: 100%;
      border: 0;
      background: transparent;
    }

    @media (max-width: 1100px) {
      body {
        grid-template-columns: 1fr;
        grid-template-rows: minmax(520px, 58vh) auto;
      }
    }
  </style>
</head>
<body>
  <section class="panel left">
    <div class="bar">
      <h1 class="title" id="page-title"></h1>
      <div class="meta" id="page-meta"></div>
    </div>
    <div class="bar">
		      <div class="toolbar">
		        <input id="search-box" type="search" placeholder="Search block id, for example BB6 or .L_x_45">
		        <button id="search-btn" type="button">Find Block</button>
		        <select id="focus-mode-select" class="mode-select" title="Block focus highlight mode">
		          <option value="self">Only Self</option>
		          <option value="upstream">Upstream</option>
		          <option value="downstream">Downstream</option>
		          <option value="both" selected>Upstream + Downstream</option>
		        </select>
		        <label class="search-toggle"><input id="focus-pinned-only" type="checkbox">Pinned Only Path</label>
		        <button id="find-path-btn" type="button">Find Path</button>
		        <button id="pipeline-analysis-btn" type="button">Pipeline Analysis</button>
		        <button id="fit-btn" type="button">Fit Graph</button>
	        <button id="reset-btn" type="button">Reset View</button>
	        <button id="zoom-in-btn" type="button">Zoom In</button>
	        <button id="zoom-out-btn" type="button">Zoom Out</button>
	      </div>
	      <div class="toolbar" style="margin-top: 10px;">
	        <input id="instr-search-box" type="search" placeholder="Search instruction text, for example BRA or TCGEN05">
	        <button id="instr-search-btn" type="button">Find Instr</button>
	        <button id="instr-clear-btn" type="button">Clear Instr</button>
	        <button id="instr-pin-btn" type="button" class="pin-button">Pin Highlight</button>
	        <label class="search-toggle"><input id="instr-search-regex" type="checkbox">Regex</label>
	        <label class="search-toggle"><input id="instr-search-opcode-only" type="checkbox">Opcode Only</label>
	      </div>
	      <div class="fn-tabs" id="function-tabs" style="margin-top: 12px;"></div>
	    </div>
    <div class="graph-wrap">
      <svg id="graph-svg" viewBox="0 0 1600 1000" aria-label="Control flow graph">
        <defs>
          <marker id="arrow-default" markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto">
            <path d="M 0 0 L 12 6 L 0 12 z" fill="var(--edge)"></path>
          </marker>
          <marker id="arrow-taken" markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto">
            <path d="M 0 0 L 12 6 L 0 12 z" fill="var(--taken)"></path>
          </marker>
          <marker id="arrow-fallthrough" markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto">
            <path d="M 0 0 L 12 6 L 0 12 z" fill="var(--fallthrough)"></path>
          </marker>
          <marker id="arrow-loop" markerWidth="12" markerHeight="12" refX="10" refY="6" orient="auto">
            <path d="M 0 0 L 12 6 L 0 12 z" fill="var(--loop)"></path>
          </marker>
        </defs>
        <g id="graph-root"></g>
      </svg>
    </div>
  </section>

  <aside class="panel right">
    <div class="bar">
      <div class="stats" id="stats"></div>
    </div>
	    <div class="detail-head">
	      <h2 class="detail-title" id="detail-title">Select a block</h2>
	      <p class="detail-meta" id="detail-meta">Click a block in the graph to inspect its full code.</p>
	    </div>
	    <div class="right-tab-bar">
	      <button id="detail-tab-inspect" type="button" class="right-tab-btn active">Inspect</button>
	      <button id="detail-tab-code" type="button" class="right-tab-btn">Code</button>
	    </div>
	    <div class="right-content">
	      <section class="tab-pane inspect-pane active" id="detail-pane-inspect">
		    <div class="search-panel" id="search-panel">
		      <div class="search-panel-head">
		        <div class="search-panel-title">Instruction Search</div>
		        <div class="search-panel-summary" id="instr-search-summary">No active search.</div>
		      </div>
		      <div class="search-pins" id="instr-search-pins"></div>
		      <div class="search-results" id="instr-search-results"></div>
		    </div>
		    <div class="path-panel" id="path-panel">
		      <div class="path-panel-title">Path Analysis</div>
		      <div class="path-endpoints" id="path-endpoints">
		        <div class="path-endpoint">
		          <strong>From</strong><span id="path-source-label">First pinned search</span>
		          <select id="path-source-select" class="mode-select"></select>
		        </div>
		        <div class="path-swap">
		          <button id="path-swap-btn" type="button">Swap From/To</button>
		        </div>
		        <div class="path-endpoint">
		          <strong>To</strong><span id="path-target-label">Second pinned search</span>
		          <select id="path-target-select" class="mode-select"></select>
		        </div>
		      </div>
		      <div class="path-panel-summary" id="path-summary">Choose From and To from the pinned searches, then click Find Path.</div>
		      <div class="path-results" id="path-results"></div>
		    </div>
		    <div class="detail-links" id="detail-links"></div>
	    <div class="legend">
	      <span><i class="swatch"></i> default edge</span>
	      <span><i class="swatch taken"></i> branch taken</span>
      <span><i class="swatch fallthrough"></i> fallthrough</span>
      <span><i class="swatch loop"></i> self loop</span>
    </div>
	      </section>
	      <section class="tab-pane code-pane" id="detail-pane-code">
    <pre id="detail-code">No block selected yet.</pre>
	      </section>
	    </div>
    <div class="footer-note">
      Single-file HTML generated from <code>nvdisasm -bbcfg -poff</code>. The graph is draggable and zoomable with mouse wheel.
    </div>
  </aside>

  <div class="analysis-overlay" id="pipeline-analysis-overlay" aria-hidden="true">
    <div class="analysis-overlay-shell">
      <div class="analysis-overlay-bar">
        <div>
          <div class="analysis-overlay-title">Pipeline Analysis</div>
          <div class="analysis-overlay-meta">Single-file embedded analysis view for tracked instruction families.</div>
        </div>
        <button id="pipeline-analysis-close-btn" type="button">Back To CFG Viewer</button>
      </div>
      <iframe id="pipeline-analysis-frame" class="analysis-overlay-frame" title="Pipeline analysis"></iframe>
    </div>
  </div>

  <script id="cfg-data" type="application/json">__DATA_JSON__</script>
  <script id="pipeline-analysis-html" type="application/json">__PIPELINE_ANALYSIS_JSON__</script>
  <script>
    const data = JSON.parse(document.getElementById("cfg-data").textContent);
    const pipelineAnalysisHtml = JSON.parse(document.getElementById("pipeline-analysis-html").textContent);

    const NODE_W = 190;
    const NODE_H = 62;
    const graphSvg = document.getElementById("graph-svg");
    const graphRoot = document.getElementById("graph-root");
    const pageTitle = document.getElementById("page-title");
    const pageMeta = document.getElementById("page-meta");
    const functionTabs = document.getElementById("function-tabs");
    const statsBox = document.getElementById("stats");
    const detailTitle = document.getElementById("detail-title");
    const detailMeta = document.getElementById("detail-meta");
	    const detailLinks = document.getElementById("detail-links");
	    const detailCode = document.getElementById("detail-code");
	    const detailTabInspect = document.getElementById("detail-tab-inspect");
	    const detailTabCode = document.getElementById("detail-tab-code");
	    const detailPaneInspect = document.getElementById("detail-pane-inspect");
	    const detailPaneCode = document.getElementById("detail-pane-code");
	    const searchBox = document.getElementById("search-box");
	    const focusModeSelect = document.getElementById("focus-mode-select");
	    const focusPinnedOnly = document.getElementById("focus-pinned-only");
	    const findPathBtn = document.getElementById("find-path-btn");
	    const pipelineAnalysisBtn = document.getElementById("pipeline-analysis-btn");
	    const pipelineAnalysisOverlay = document.getElementById("pipeline-analysis-overlay");
	    const pipelineAnalysisCloseBtn = document.getElementById("pipeline-analysis-close-btn");
	    const pipelineAnalysisFrame = document.getElementById("pipeline-analysis-frame");
	    const instrSearchBox = document.getElementById("instr-search-box");
	    const instrSearchSummary = document.getElementById("instr-search-summary");
	    const instrSearchPins = document.getElementById("instr-search-pins");
	    const instrSearchResults = document.getElementById("instr-search-results");
	    const pathSummary = document.getElementById("path-summary");
	    const pathResults = document.getElementById("path-results");
	    const pathSourceLabel = document.getElementById("path-source-label");
	    const pathTargetLabel = document.getElementById("path-target-label");
	    const pathSourceSelect = document.getElementById("path-source-select");
	    const pathTargetSelect = document.getElementById("path-target-select");
	    const pathSwapBtn = document.getElementById("path-swap-btn");
	    const instrPinBtn = document.getElementById("instr-pin-btn");
	    const instrSearchRegex = document.getElementById("instr-search-regex");
	    const instrSearchOpcodeOnly = document.getElementById("instr-search-opcode-only");
	    const BRANCH_OPCODE_RE = /\b(BRA(?:\.[A-Z0-9_]+)?|CALL(?:\.[A-Z0-9_]+)?|RET(?:\.[A-Z0-9_]+)?|BSSY(?:\.[A-Z0-9_]+)?|BSYNC(?:\.[A-Z0-9_]+)?|BRX(?:\.[A-Z0-9_]+)?|JMP(?:\.[A-Z0-9_]+)?|EXIT(?:\.[A-Z0-9_]+)?|SSY(?:\.[A-Z0-9_]+)?|PBK(?:\.[A-Z0-9_]+)?|BRK(?:\.[A-Z0-9_]+)?)\b/g;
	    const OFFSET_CAPTURE_RE = /^([0-9a-fA-F]+:)(\s*)/;
	    const STORAGE_KEY = `cubin-cfg-html:pins:${data.source_path}`;
	    const BLOCK_PIN_STORAGE_KEY = `cubin-cfg-html:block-pins:${data.source_path}`;
	    const FOCUS_MODE_STORAGE_KEY = `cubin-cfg-html:focus-mode:${data.source_path}`;
	    const FOCUS_PINNED_ONLY_STORAGE_KEY = `cubin-cfg-html:focus-pinned-only:${data.source_path}`;
	    const RIGHT_TAB_STORAGE_KEY = `cubin-cfg-html:right-tab:${data.source_path}`;

	    const state = {
	      functionIndex: 0,
	      selectedNodeId: null,
	      selectedSearchNodeId: null,
	      selectedSearchLineIndex: null,
	      instructionSearch: "",
	      pinnedInstructionSearches: [],
	      pinnedBlocks: [],
	      focusMode: "both",
	      focusPinnedOnly: false,
	      instructionResults: [],
	      selectedPathNodes: [],
	      selectedPathResultId: "",
	      pathSourceMode: "",
	      pathTargetMode: "",
	      rightTab: "inspect",
	      zoom: 1,
      panX: 0,
      panY: 0,
      dragStartX: 0,
      dragStartY: 0,
      dragPanX: 0,
      dragPanY: 0,
	      dragging: false,
	      dragMoved: false,
	    };
	    let pipelineAnalysisLoaded = false;

    pageTitle.textContent = data.title;
    pageMeta.innerHTML = [
      `<strong>Source:</strong> ${escapeHtml(data.source_path)}`,
      `<strong>Generated:</strong> ${escapeHtml(data.generated_at)}`,
      `<strong>nvdisasm:</strong> ${escapeHtml(data.nvdisasm_path)}`
    ].join("<br>");

    function escapeHtml(text) {
      return text
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;");
    }

    function escapeRegExp(text) {
      return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    }

	    function currentFunction() {
	      return data.functions[state.functionIndex];
	    }

	    function loadPinnedSearches() {
	      try {
	        const raw = window.localStorage.getItem(STORAGE_KEY);
	        if (!raw) {
	          return [];
	        }
	        const parsed = JSON.parse(raw);
	        if (!Array.isArray(parsed)) {
	          return [];
	        }
	        return parsed.filter((item) => item && typeof item.query === "string").map((item) => ({
	          query: item.query,
	          regex: !!item.regex,
	          opcodeOnly: !!item.opcodeOnly,
	        }));
	      } catch {
	        return [];
	      }
	    }

	    function savePinnedSearches() {
	      try {
	        window.localStorage.setItem(STORAGE_KEY, JSON.stringify(state.pinnedInstructionSearches));
	      } catch {
	        // Ignore storage failures and keep in-memory behavior.
	      }
	    }

	    function loadPinnedBlocks() {
	      try {
	        const raw = window.localStorage.getItem(BLOCK_PIN_STORAGE_KEY);
	        if (!raw) {
	          return [];
	        }
	        const parsed = JSON.parse(raw);
	        return Array.isArray(parsed) ? parsed.filter((item) => typeof item === "string") : [];
	      } catch {
	        return [];
	      }
	    }

	    function savePinnedBlocks() {
	      try {
	        window.localStorage.setItem(BLOCK_PIN_STORAGE_KEY, JSON.stringify(state.pinnedBlocks));
	      } catch {
	        // Ignore storage failures and keep in-memory behavior.
	      }
	    }

	    function isBlockPinned(nodeId) {
	      return state.pinnedBlocks.includes(nodeId);
	    }

	    function loadFocusMode() {
	      try {
	        const raw = window.localStorage.getItem(FOCUS_MODE_STORAGE_KEY);
	        return raw || "both";
	      } catch {
	        return "both";
	      }
	    }

	    function saveFocusMode() {
	      try {
	        window.localStorage.setItem(FOCUS_MODE_STORAGE_KEY, state.focusMode);
	      } catch {
	        // Ignore storage failures and keep in-memory behavior.
	      }
	    }

	    function togglePinnedBlock(nodeId) {
	      if (isBlockPinned(nodeId)) {
	        state.pinnedBlocks = state.pinnedBlocks.filter((item) => item !== nodeId);
	      } else {
	        state.pinnedBlocks = [...state.pinnedBlocks, nodeId];
	      }
	      savePinnedBlocks();
	      renderGraph();
	    }

	    function clearPathResults() {
	      state.selectedPathNodes = [];
	      state.selectedPathResultId = "";
	    }

	    function reachablePinnedNeighbors(nodeId, direction) {
	      const adjacency = currentAdjacency();
	      const edges = direction === "upstream"
	        ? (adjacency.incoming.get(nodeId) || [])
	        : (adjacency.outgoing.get(nodeId) || []);
	      return edges
	        .map((edge) => direction === "upstream" ? edge.source : edge.target)
	        .filter((neighborId) => !state.focusPinnedOnly || isBlockPinned(neighborId));
	    }

	    function bfsPath(startId, goalSet, direction) {
	      const queue = [[startId]];
	      const visited = new Set([startId]);

	      while (queue.length > 0) {
	        const path = queue.shift();
	        const current = path[path.length - 1];
	        const neighbors = reachablePinnedNeighbors(current, direction);
	        for (const next of neighbors) {
	          if (visited.has(next)) {
	            continue;
	          }
	          const nextPath = [...path, next];
	          if (goalSet.has(next)) {
	            return nextPath;
	          }
	          visited.add(next);
	          queue.push(nextPath);
	        }
	      }

	      return null;
	    }

	    function bfsPathWithBridge(startId, goalSet, allowedCategories) {
	      const adjacency = currentAdjacency();
	      const queue = [[startId]];
	      const visited = new Set([startId]);

	      while (queue.length > 0) {
	        const path = queue.shift();
	        const current = path[path.length - 1];
	        const edges = adjacency.outgoing.get(current) || [];
	        for (const edge of edges) {
	          const next = edge.target;
	          if (visited.has(next)) {
	            continue;
	          }
	          const category = blockCategory(next);
	          if (!goalSet.has(next) && !allowedCategories.has(category)) {
	            continue;
	          }
	          const nextPath = [...path, next];
	          if (goalSet.has(next)) {
	            return nextPath;
	          }
	          visited.add(next);
	          queue.push(nextPath);
	        }
	      }

	      return null;
	    }

	    function blockCategory(nodeId) {
	      const node = currentFunction().nodes.find((item) => item.id === nodeId);
	      if (!node) {
	        return "other";
	      }
	      const code = node.code;
	      if (/UTCHMMA/.test(code)) {
	        return "mma";
	      }
	      if (/\bLDTM\.[A-Za-z0-9_]+\b/.test(code)) {
	        return "ldtm";
	      }
	      if (/\bSTTM\.[A-Za-z0-9_]+\b/.test(code)) {
	        return "sttm";
	      }
	      if (/UTMALDG\.2D/.test(code)) {
	        return "utmaldg";
	      }
	      if (/UTMASTG\.2D/.test(code)) {
	        return "utmastg";
	      }
	      if (/SYNCS\.PHASECHK|SYNCS\.ARRIVE|FENCE\.VIEW\.ASYNC|MEMBAR\.ALL\.CTA/.test(code)) {
	        return "sync";
	      }
	      return "other";
	    }

	    function findPinnedPaths() {
	      clearPathResults();
	      const searches = state.pinnedInstructionSearches.slice();
	      const searchA = searches.find((item) => searchKey(item) === state.pathSourceMode);
	      const searchB = searches.find((item) => searchKey(item) === state.pathTargetMode);

	      if (!searchA || !searchB) {
	        pathSummary.textContent = "Path search needs two pinned instruction searches.";
	        pathResults.innerHTML = `<div class="search-empty">Pin at least two instruction searches, choose Search A and Search B, then click <code>Find Path</code>.</div>`;
	        renderGraph();
	        return;
	      }

	      const sources = Array.from(new Set(computeInstructionResults(searchA).map((item) => item.nodeId)));
	      const targets = Array.from(new Set(computeInstructionResults(searchB).map((item) => item.nodeId)));
	      const targetSet = new Set(targets);

	      pathSourceLabel.textContent = `${searchA.query}${searchModeLabel(searchA)} · ${sources.length} block(s)`;
	      pathTargetLabel.textContent = `${searchB.query}${searchModeLabel(searchB)} · ${targets.length} block(s)`;

	      if (sources.length === 0 || targets.length === 0) {
	        pathSummary.textContent = "Pinned searches did not resolve to usable BB sets.";
	        pathResults.innerHTML = `<div class="search-empty">At least one selected search has no matching BB blocks in the current function.</div>`;
	        renderGraph();
	        return;
	      }

	      const directed = new Map();
	      currentFunction().nodes.forEach((node) => directed.set(node.id, new Set()));
	      currentFunction().edges.forEach((edge) => {
	        directed.get(edge.source).add(edge.target);
	      });

	      function shortestPath(startId, goalSet) {
	        const queue = [[startId]];
	        const visited = new Set([startId]);
	        while (queue.length > 0) {
	          const path = queue.shift();
	          const current = path[path.length - 1];
	          for (const next of directed.get(current) || []) {
	            if (visited.has(next)) continue;
	            const nextPath = [...path, next];
	            if (goalSet.has(next)) return nextPath;
	            visited.add(next);
	            queue.push(nextPath);
	          }
	        }
	        return null;
	      }

	      const results = [];
	      sources.forEach((sourceId) => {
	        const path = shortestPath(sourceId, targetSet);
	        if (!path) return;
	        results.push({
	          id: `${sourceId}->${path[path.length - 1]}`,
	          sourceId,
	          targetId: path[path.length - 1],
	          path,
	          bridge: path.slice(1, -1),
	        });
	      });

	      function isSuffixPath(shorter, longer) {
	        if (shorter.length >= longer.length) {
	          return false;
	        }
	        const offset = longer.length - shorter.length;
	        for (let i = 0; i < shorter.length; i += 1) {
	          if (shorter[i] !== longer[i + offset]) {
	            return false;
	          }
	        }
	        return true;
	      }

	      const exactDedup = [];
	      const seenPathKeys = new Set();
	      results.forEach((result) => {
	        const key = result.path.join("->");
	        if (seenPathKeys.has(key)) {
	          return;
	        }
	        seenPathKeys.add(key);
	        exactDedup.push(result);
	      });

	      const collapsedResults = exactDedup.filter((candidate, index) => {
	        return !exactDedup.some((other, otherIndex) => {
	          if (index === otherIndex) {
	            return false;
	          }
	          return candidate.targetId === other.targetId && isSuffixPath(candidate.path, other.path);
	        });
	      });

	      if (collapsedResults.length === 0) {
	        pathSummary.textContent = `No directed execution path was found from ${searchA.query} to ${searchB.query}.`;
	        pathResults.innerHTML = `<div class="search-empty">No directed CFG path was found from Search A to Search B in the current function.</div>`;
	        renderGraph();
	        return;
	      }

	      collapsedResults.sort((left, right) => left.path.length - right.path.length);
	      state.selectedPathResultId = collapsedResults[0].id;
	      state.selectedPathNodes = collapsedResults[0].path;
	      pathSummary.textContent = `${collapsedResults.length} directed execution path${collapsedResults.length === 1 ? "" : "s"} found from ${searchA.query} to ${searchB.query}.`;
	      pathResults.innerHTML = "";
	      collapsedResults.forEach((result) => {
	        const button = document.createElement("button");
	        button.type = "button";
	        button.className = "path-result";
	        if (result.id === state.selectedPathResultId) {
	          button.classList.add("active");
	        }
	        button.innerHTML = [
	          `<span class="path-result-meta">${escapeHtml(result.sourceId)} -> ${escapeHtml(result.targetId)} · ${result.path.length - 1} hops</span>`,
	          `<span class="path-result-body">${escapeHtml(result.path.join(" -> "))}</span>`
	        ].join("");
	        button.addEventListener("click", () => {
	          state.selectedPathResultId = result.id;
	          state.selectedPathNodes = result.path;
	          renderGraph();
	          renderPathPanel(collapsedResults);
	          centerOnNode(result.targetId);
	        });
	        pathResults.appendChild(button);
	      });
	      renderGraph();
	      centerOnNode(collapsedResults[0].targetId);
	    }

	    function renderPathPanel(results = null) {
	      if (!results || results.length === 0) {
	        return;
	      }
	      pathResults.querySelectorAll(".path-result").forEach((element) => {
	        element.classList.toggle("active", element.querySelector(".path-result-meta") && element.textContent.includes(state.selectedPathResultId));
	      });
	    }

	    function loadFocusPinnedOnly() {
	      try {
	        return window.localStorage.getItem(FOCUS_PINNED_ONLY_STORAGE_KEY) === "1";
	      } catch {
	        return false;
	      }
	    }

	    function saveFocusPinnedOnly() {
	      try {
	        window.localStorage.setItem(FOCUS_PINNED_ONLY_STORAGE_KEY, state.focusPinnedOnly ? "1" : "0");
	      } catch {
	        // Ignore storage failures and keep in-memory behavior.
	      }
	    }

	    function loadRightTab() {
	      try {
	        const raw = window.localStorage.getItem(RIGHT_TAB_STORAGE_KEY);
	        return raw === "code" ? "code" : "inspect";
	      } catch {
	        return "inspect";
	      }
	    }

	    function saveRightTab() {
	      try {
	        window.localStorage.setItem(RIGHT_TAB_STORAGE_KEY, state.rightTab);
	      } catch {
	        // Ignore storage failures and keep in-memory behavior.
	      }
	    }

	    function renderRightTab() {
	      const inspectActive = state.rightTab !== "code";
	      detailTabInspect.classList.toggle("active", inspectActive);
	      detailTabCode.classList.toggle("active", !inspectActive);
	      detailPaneInspect.classList.toggle("active", inspectActive);
	      detailPaneCode.classList.toggle("active", !inspectActive);
	    }

	    function setRightTab(tabName) {
	      state.rightTab = tabName === "code" ? "code" : "inspect";
	      saveRightTab();
	      renderRightTab();
	    }

	    function currentInstructionQueryLower() {
	      return state.instructionSearch.trim().toLowerCase();
	    }

	    function searchModeLabel(search) {
	      const modeBits = [];
	      if (search.regex) {
	        modeBits.push("regex");
	      }
	      if (search.opcodeOnly) {
	        modeBits.push("opcode");
	      }
	      return modeBits.length ? ` (${modeBits.join(", ")})` : "";
	    }

	    function searchKey(search) {
	      return `${search.query}__${search.regex ? 1 : 0}__${search.opcodeOnly ? 1 : 0}`;
	    }

	    function pinColorClass(index) {
	      return `pin-${index % 6}`;
	    }

	    function buildInstructionMatchers(search) {
	      const query = search.query.trim();
	      if (!query) {
	        return { test: null, highlight: null, error: "" };
	      }
	      const source = search.regex ? query : escapeRegExp(query);
	      try {
	        return {
	          test: new RegExp(source, "i"),
	          highlight: new RegExp(source, "ig"),
	          error: "",
	        };
	      } catch (error) {
	        return {
	          test: null,
	          highlight: null,
	          error: error.message || "Invalid regular expression",
	        };
	      }
	    }

	    function currentSearchDescriptor() {
	      return {
	        query: state.instructionSearch,
	        regex: !!instrSearchRegex.checked,
	        opcodeOnly: !!instrSearchOpcodeOnly.checked,
	      };
	    }

	    function parseInstructionLine(line) {
	      const trimmed = line.trim();
	      if (!trimmed) {
	        return { offset: "", gapAfterOffset: "", predicatePrefix: "", opcode: "", rest: "", isLabel: false };
	      }
	      if (/^[.$A-Za-z_][^\s]*:$/.test(trimmed)) {
	        return { offset: "", gapAfterOffset: "", predicatePrefix: "", opcode: "", rest: line, isLabel: true };
	      }
	      let remaining = line;
	      let offset = "";
	      let gapAfterOffset = "";
	      const offsetMatch = remaining.match(/^([0-9a-fA-F]+:)(\s*)/);
	      if (offsetMatch) {
	        offset = offsetMatch[1];
	        gapAfterOffset = offsetMatch[2];
	        remaining = remaining.slice(offsetMatch[0].length);
	      }
	      let predicatePrefix = "";
	      const predicateMatch = remaining.match(/^(\s*(?:@\S+\s+)*)/);
	      if (predicateMatch) {
	        predicatePrefix = predicateMatch[0];
	        remaining = remaining.slice(predicatePrefix.length);
	      }
	      let opcode = "";
	      const opcodeMatch = remaining.match(/^([A-Z][A-Z0-9_.]*)/);
	      if (opcodeMatch) {
	        opcode = opcodeMatch[1];
	        remaining = remaining.slice(opcode.length);
	      }
	      return { offset, gapAfterOffset, predicatePrefix, opcode, rest: remaining, isLabel: false };
	    }

	    function searchTargetForLine(line, search) {
	      if (search.opcodeOnly) {
	        return parseInstructionLine(line).opcode;
	      }
	      return line;
	    }

    function currentNodeOrderMap() {
      const fn = currentFunction();
      if (!fn._nodeOrderMap) {
        fn._nodeOrderMap = new Map(fn.nodes.map((node, index) => [node.id, index]));
      }
      return fn._nodeOrderMap;
    }

    function currentAdjacency() {
      const fn = currentFunction();
      if (fn._adjacency) {
        return fn._adjacency;
      }

      const incoming = new Map();
      const outgoing = new Map();
      fn.nodes.forEach((node) => {
        incoming.set(node.id, []);
        outgoing.set(node.id, []);
      });

      fn.edges.forEach((edge) => {
        outgoing.get(edge.source).push(edge);
        incoming.get(edge.target).push(edge);
      });

      fn._adjacency = { incoming, outgoing };
      return fn._adjacency;
    }

    function roleLabel(role) {
      if (role === "taken") {
        return "taken";
      }
      if (role === "fallthrough") {
        return "fallthrough";
      }
      if (role === "loop") {
        return "loop";
      }
      return "edge";
    }

    function summarizeNeighborEdges(edges, key) {
      const orderMap = currentNodeOrderMap();
      const grouped = new Map();
      edges.forEach((edge) => {
        const nodeId = edge[key];
        if (!grouped.has(nodeId)) {
          grouped.set(nodeId, { nodeId, roles: new Set() });
        }
        grouped.get(nodeId).roles.add(roleLabel(edge.role));
      });
      return Array.from(grouped.values())
        .sort((left, right) => (orderMap.get(left.nodeId) ?? 0) - (orderMap.get(right.nodeId) ?? 0))
        .map((entry) => ({
          nodeId: entry.nodeId,
          roles: Array.from(entry.roles),
        }));
    }

    function renderNeighborGroup(title, items) {
      const wrapper = document.createElement("div");
      wrapper.className = "detail-link-group";

      const heading = document.createElement("div");
      heading.className = "detail-link-title";
      heading.textContent = title;
      wrapper.appendChild(heading);

      const list = document.createElement("div");
      list.className = "detail-link-list";

      if (items.length === 0) {
        const empty = document.createElement("span");
        empty.className = "detail-link empty";
        empty.textContent = "none";
        list.appendChild(empty);
      } else {
        items.forEach((item) => {
          const button = document.createElement("button");
          button.type = "button";
          button.className = "detail-link";
          const roleSuffix = item.roles.length ? ` · ${item.roles.join("/")}` : "";
          button.textContent = `${item.nodeId}${roleSuffix}`;
          button.addEventListener("click", () => {
            navigateToNode(item.nodeId);
          });
          list.appendChild(button);
        });
      }

      wrapper.appendChild(list);
      return wrapper;
    }

	    function highlightText(text, matcher) {
	      const escapedLine = escapeHtml(text || " ");
	      if (!matcher) {
	        return escapedLine;
	      }
	      matcher.lastIndex = 0;
	      return escapedLine.replace(matcher, (match) => `<span class="search-hit-text">${match}</span>`);
	    }

	    function highlightSnippet(line, queryOrSearch) {
	      const search = typeof queryOrSearch === "string"
	        ? { query: queryOrSearch, regex: false, opcodeOnly: false }
	        : queryOrSearch;
	      const matchers = buildInstructionMatchers(search);
	      if (!search.query.trim() || matchers.error) {
	        return escapeHtml(line || " ");
	      }
	      if (!search.opcodeOnly) {
	        return highlightText(line, matchers.highlight);
	      }
	      const parsed = parseInstructionLine(line);
	      if (parsed.isLabel || !parsed.opcode) {
	        return escapeHtml(line || " ");
	      }
	      return [
	        parsed.offset ? `<span class="code-offset">${escapeHtml(parsed.offset)}</span>${escapeHtml(parsed.gapAfterOffset)}` : "",
	        escapeHtml(parsed.predicatePrefix),
	        `<span class="code-op">${highlightText(parsed.opcode, matchers.highlight)}</span>`,
	        escapeHtml(parsed.rest),
	      ].join("");
	    }

	    function renderCodeHtml(code) {
	      const lines = code.split("\n");
	      const activeSearch = currentSearchDescriptor();
	      const activeMatchers = buildInstructionMatchers(activeSearch);
	      const selectedNodeId = state.selectedSearchNodeId;
	      const selectedLineIndex = state.selectedSearchLineIndex;
	      const pinnedSearches = state.pinnedInstructionSearches
	        .map((item, index) => ({ ...item, pinColorClass: pinColorClass(index) }))
	        .filter((item) => !item.error);

	      return lines.map((line, lineIndex) => {
	        const parsed = parseInstructionLine(line);
	        const classes = ["code-line"];
	        if (parsed.isLabel) {
	          classes.push("code-line-label");
	        }
	        if (BRANCH_OPCODE_RE.test(line)) {
	          classes.push("code-line-branch");
	        }
	        BRANCH_OPCODE_RE.lastIndex = 0;
	        const lineMatches = activeMatchers.test && activeMatchers.test.test(searchTargetForLine(line, activeSearch) || "");
	        if (lineMatches) {
	          classes.push("code-line-search");
	        }
	        if (lineMatches && selectedNodeId === state.selectedNodeId && selectedLineIndex === lineIndex) {
	          classes.push("code-line-search-active");
	        }

	        let html = "";
	        if (parsed.isLabel) {
	          html = highlightText(line, activeMatchers.highlight);
	        } else {
	          html += parsed.offset ? `<span class="code-offset">${escapeHtml(parsed.offset)}</span>${escapeHtml(parsed.gapAfterOffset)}` : "";
	          html += escapeHtml(parsed.predicatePrefix);
	          html += parsed.opcode ? `<span class="code-op">${highlightText(parsed.opcode, activeSearch.opcodeOnly ? activeMatchers.highlight : null)}</span>` : "";
	          html += activeSearch.opcodeOnly ? escapeHtml(parsed.rest) : highlightText(parsed.rest, activeMatchers.highlight);
	        }
	        html = html.replace(/`(\([^`]+\))/g, '`<span class="code-target">$1</span>');
	        pinnedSearches.forEach((search) => {
	          const matchers = buildInstructionMatchers(search);
	          const target = searchTargetForLine(line, search) || "";
	          if (!matchers.error && matchers.test && matchers.test.test(target)) {
	            classes.push(`code-line-${search.pinColorClass}`);
	          }
	        });
	        return `<span class="${classes.join(" ")}">${html || "&nbsp;"}</span>`;
	      }).join("\n");
	    }

	    function computeInstructionResults(search) {
	      const matchers = buildInstructionMatchers(search);
	      if (!search.query.trim() || matchers.error || !matchers.test) {
	        return [];
	      }

	      const results = [];
	      currentFunction().nodes.forEach((node) => {
	        const lines = node.code.split("\n");
	        lines.forEach((line, lineIndex) => {
	          const target = searchTargetForLine(line, search) || "";
	          if (matchers.test.test(target)) {
	            results.push({ nodeId: node.id, lineIndex, line });
	          }
	        });
	      });
	      return results;
	    }

	    function renderInstructionSearchPanel() {
	      const search = currentSearchDescriptor();
	      const query = search.query.trim();
	      instrSearchResults.innerHTML = "";
	      instrSearchPins.innerHTML = "";

	      state.pinnedInstructionSearches.forEach((pinned, index) => {
	        const chip = document.createElement("div");
	        chip.className = `search-pin-chip ${pinColorClass(index)}`;
	        chip.style.cursor = "pointer";
	        chip.title = "Show BB matches for this pinned search";
	        chip.addEventListener("click", () => {
	          state.instructionSearch = pinned.query;
	          instrSearchBox.value = pinned.query;
	          instrSearchRegex.checked = !!pinned.regex;
	          instrSearchOpcodeOnly.checked = !!pinned.opcodeOnly;
	          syncInstructionSearchSelection();
	          renderGraph();
	          renderDetail();
	        });

	        const label = document.createElement("span");
	        label.className = "search-pin-label";
	        label.textContent = `${pinned.query}${searchModeLabel(pinned)} (${computeInstructionResults(pinned).length})`;
	        chip.appendChild(label);

	        const remove = document.createElement("button");
	        remove.type = "button";
	        remove.className = "search-pin-remove";
	        remove.textContent = "×";
	        remove.title = "Remove pinned highlight";
	        remove.addEventListener("click", (event) => {
	          event.stopPropagation();
	          state.pinnedInstructionSearches.splice(index, 1);
	          savePinnedSearches();
	          populatePathSelectors();
	          renderGraph();
	          renderDetail();
	        });
	        chip.appendChild(remove);
	        instrSearchPins.appendChild(chip);
	      });

	      if (!query) {
	        instrSearchSummary.textContent = "No active search.";
        const empty = document.createElement("div");
        empty.className = "search-empty";
        empty.textContent = "Search for an instruction substring such as BRA, LDTM, STS.128, HMMA, or any custom mnemonic fragment.";
        instrSearchResults.appendChild(empty);
        return;
      }

	      instrSearchSummary.textContent = `${state.instructionResults.length} match${state.instructionResults.length === 1 ? "" : "es"} for "${query}"${searchModeLabel(search)}. Matching BBs are highlighted in the graph.`;
	      instrPinBtn.classList.toggle("active", state.pinnedInstructionSearches.some((item) => item.query === search.query && item.regex === search.regex && item.opcodeOnly === search.opcodeOnly));

	      if (state.instructionResults.length === 0) {
	        const empty = document.createElement("div");
        empty.className = "search-empty";
        empty.textContent = "No matching instruction lines were found in the current function.";
        instrSearchResults.appendChild(empty);
        return;
      }

	      state.instructionResults.forEach((result) => {
	        const button = document.createElement("button");
        button.type = "button";
        button.className = "search-result";
        if (state.selectedSearchNodeId === result.nodeId && state.selectedSearchLineIndex === result.lineIndex) {
          button.classList.add("active");
        }
	        button.innerHTML = [
	          `<span class="search-result-meta">${escapeHtml(result.nodeId)} · line ${result.lineIndex + 1}</span>`,
	          `<span class="search-result-snippet">${highlightSnippet(result.line, search)}</span>`
	        ].join("");
        button.addEventListener("click", () => {
          state.selectedSearchNodeId = result.nodeId;
          state.selectedSearchLineIndex = result.lineIndex;
          navigateToNode(result.nodeId, { preserveSearchSelection: true });
        });
        instrSearchResults.appendChild(button);
      });
    }

	    function syncInstructionSearchSelection() {
	      const search = currentSearchDescriptor();
	      if (!search.query.trim()) {
	        state.instructionResults = [];
	        state.selectedSearchNodeId = null;
	        state.selectedSearchLineIndex = null;
	        return;
	      }

	      state.instructionResults = computeInstructionResults(search);
	      const stillSelected = state.instructionResults.find(
	        (item) => item.nodeId === state.selectedSearchNodeId && item.lineIndex === state.selectedSearchLineIndex
	      );

      if (!stillSelected) {
        const first = state.instructionResults[0] || null;
        state.selectedSearchNodeId = first ? first.nodeId : null;
        state.selectedSearchLineIndex = first ? first.lineIndex : null;
      }
    }

    function navigateToNode(nodeId, options = {}) {
      const center = options.center !== false;
      const preserveSearchSelection = options.preserveSearchSelection === true;
      state.selectedNodeId = nodeId;
	      if (!preserveSearchSelection && state.instructionSearch.trim()) {
	        const firstForNode = state.instructionResults.find((item) => item.nodeId === nodeId);
        if (firstForNode) {
          state.selectedSearchNodeId = firstForNode.nodeId;
          state.selectedSearchLineIndex = firstForNode.lineIndex;
        }
      }
      renderGraph();
      renderDetail();
      if (center) {
        centerOnNode(nodeId);
      }
    }

    function nodeHighlightState(nodeId) {
	      const matchedNodeIds = new Set();
	      const pinnedNodeToColor = new Map();
	      if (state.instructionSearch.trim()) {
	        state.instructionResults.forEach((item) => matchedNodeIds.add(item.nodeId));
	      }
	      state.pinnedInstructionSearches.forEach((search, index) => {
	        const colorClass = pinColorClass(index);
	        computeInstructionResults(search).forEach((item) => {
	          matchedNodeIds.add(item.nodeId);
	          if (!pinnedNodeToColor.has(item.nodeId)) {
	            pinnedNodeToColor.set(item.nodeId, colorClass);
	          }
	        });
	      });
	      if (matchedNodeIds.size > 0) {
	        if (state.selectedSearchNodeId === nodeId) {
	          return "search-active";
	        }
	        if (matchedNodeIds.has(nodeId)) {
	          return pinnedNodeToColor.get(nodeId) || "search";
	        }
	      }

	      if (isBlockPinned(nodeId)) {
	        return "block-pinned";
	      }

	      if (!state.selectedNodeId) {
	        return "none";
      }
      if (nodeId === state.selectedNodeId) {
        return "selected";
      }

	      const adjacency = currentAdjacency();
	      const incoming = (adjacency.incoming.get(state.selectedNodeId) || []).filter((edge) => !state.focusPinnedOnly || isBlockPinned(edge.source));
	      const outgoing = (adjacency.outgoing.get(state.selectedNodeId) || []).filter((edge) => !state.focusPinnedOnly || isBlockPinned(edge.target));
	      const isPred = incoming.some((edge) => edge.source === nodeId);
	      const isSucc = outgoing.some((edge) => edge.target === nodeId);

	      if (state.focusMode === "self") {
	        return "muted";
	      }
	      if (state.focusMode === "upstream") {
	        return isPred ? "predecessor" : "muted";
	      }
	      if (state.focusMode === "downstream") {
	        return isSucc ? "successor" : "muted";
	      }
	      if (isPred && isSucc) {
	        return "both";
	      }
	      if (isPred) {
	        return "predecessor";
	      }
	      if (isSucc) {
	        return "successor";
	      }
	      return "muted";
	    }

	    function nodeVisuals(highlightState) {
	      if (highlightState === "search-active") {
	        return { fill: "var(--node-search-active-fill)", stroke: "var(--node-search-active-stroke)", strokeWidth: "3.2", textFill: "#1f2528", subFill: "#855021" };
	      }
	      if (highlightState === "pin-0") {
	        return { fill: "var(--pin-0-fill)", stroke: "var(--pin-0-stroke)", strokeWidth: "2.5", textFill: "#1f2528", subFill: "var(--pin-0-stroke)" };
	      }
	      if (highlightState === "pin-1") {
	        return { fill: "var(--pin-1-fill)", stroke: "var(--pin-1-stroke)", strokeWidth: "2.5", textFill: "#1f2528", subFill: "var(--pin-1-stroke)" };
	      }
	      if (highlightState === "pin-2") {
	        return { fill: "var(--pin-2-fill)", stroke: "var(--pin-2-stroke)", strokeWidth: "2.5", textFill: "#1f2528", subFill: "var(--pin-2-stroke)" };
	      }
	      if (highlightState === "pin-3") {
	        return { fill: "var(--pin-3-fill)", stroke: "var(--pin-3-stroke)", strokeWidth: "2.5", textFill: "#1f2528", subFill: "var(--pin-3-stroke)" };
	      }
	      if (highlightState === "pin-4") {
	        return { fill: "var(--pin-4-fill)", stroke: "var(--pin-4-stroke)", strokeWidth: "2.5", textFill: "#1f2528", subFill: "var(--pin-4-stroke)" };
	      }
	      if (highlightState === "pin-5") {
	        return { fill: "var(--pin-5-fill)", stroke: "var(--pin-5-stroke)", strokeWidth: "2.5", textFill: "#1f2528", subFill: "var(--pin-5-stroke)" };
	      }
	      if (highlightState === "search") {
	        return { fill: "var(--node-search-fill)", stroke: "var(--node-search-stroke)", strokeWidth: "2.4", textFill: "#1f2528", subFill: "#8a6a17" };
	      }
	      if (highlightState === "block-pinned") {
	        return { fill: "#fffef9", stroke: "var(--block-pin-outline)", strokeWidth: "2.4", textFill: "#1f2528", subFill: "#4f5b60" };
	      }
	      if (highlightState === "selected") {
	        return { fill: "var(--node-selected-fill)", stroke: "var(--node-selected-stroke)", strokeWidth: "3.4", textFill: "#1f2528", subFill: "#7b4c32" };
	      }
      if (highlightState === "predecessor") {
        return { fill: "var(--node-pred-fill)", stroke: "var(--node-pred-stroke)", strokeWidth: "2.6", textFill: "#1f2528", subFill: "#9a5b42" };
      }
      if (highlightState === "successor") {
        return { fill: "var(--node-succ-fill)", stroke: "var(--node-succ-stroke)", strokeWidth: "2.6", textFill: "#1f2528", subFill: "#397177" };
      }
      if (highlightState === "both") {
        return { fill: "var(--node-both-fill)", stroke: "var(--node-both-stroke)", strokeWidth: "2.8", textFill: "#1f2528", subFill: "#675690" };
      }
      return { fill: "var(--node)", stroke: "var(--node-stroke)", strokeWidth: "1.5", textFill: "#1f2528", subFill: "#5e6a70" };
    }

    function edgeColor(role, active) {
      if (active) {
        return getComputedStyle(document.documentElement).getPropertyValue("--edge-active").trim();
      }
      if (role === "taken") {
        return getComputedStyle(document.documentElement).getPropertyValue("--taken").trim();
      }
      if (role === "fallthrough") {
        return getComputedStyle(document.documentElement).getPropertyValue("--fallthrough").trim();
      }
      if (role === "loop") {
        return getComputedStyle(document.documentElement).getPropertyValue("--loop").trim();
      }
      return getComputedStyle(document.documentElement).getPropertyValue("--edge").trim();
    }

    function markerId(role, active) {
      if (active) {
        return "url(#arrow-taken)";
      }
      if (role === "taken") {
        return "url(#arrow-taken)";
      }
      if (role === "fallthrough") {
        return "url(#arrow-fallthrough)";
      }
      if (role === "loop") {
        return "url(#arrow-loop)";
      }
      return "url(#arrow-default)";
    }

    function renderFunctionTabs() {
      functionTabs.innerHTML = "";
      data.functions.forEach((fn, index) => {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = `${fn.name} (${fn.nodes.length})`;
        if (index === state.functionIndex) {
          button.classList.add("active");
        }
        button.addEventListener("click", () => {
          state.functionIndex = index;
          state.selectedNodeId = fn.entry_node_id || (fn.nodes[0] ? fn.nodes[0].id : null);
          syncInstructionSearchSelection();
          if (state.selectedSearchNodeId) {
            state.selectedNodeId = state.selectedSearchNodeId;
          }
          renderFunctionTabs();
          renderStats();
          renderGraph();
          renderDetail();
          fitGraph();
          if (state.selectedNodeId) {
            centerOnNode(state.selectedNodeId);
          }
        });
        functionTabs.appendChild(button);
      });
    }

    function renderStats() {
      const fn = currentFunction();
      const edgeCount = fn.edges.length;
      const blockCount = fn.nodes.length;
      const takenCount = fn.edges.filter((edge) => edge.role === "taken").length;
      const loopCount = fn.edges.filter((edge) => edge.role === "loop").length;
      statsBox.innerHTML = "";
      [
        ["Function", fn.name],
        ["Blocks", String(blockCount)],
        ["Edges", String(edgeCount)],
        ["Taken Branches", String(takenCount + loopCount)],
      ].forEach(([label, value]) => {
        const box = document.createElement("div");
        box.className = "stat";
        box.innerHTML = `<div class="label">${escapeHtml(label)}</div><div class="value">${escapeHtml(value)}</div>`;
        statsBox.appendChild(box);
      });
    }

    function makeNodeLookup(fn) {
      const lookup = new Map();
      fn.nodes.forEach((node) => lookup.set(node.id, node));
      return lookup;
    }

    function nodeCenter(node) {
      return { x: node.layout.x, y: node.layout.y };
    }

    function makeEdgePath(edge, lookup) {
      const source = lookup.get(edge.source);
      const target = lookup.get(edge.target);
      const sourceCenter = nodeCenter(source);
      const targetCenter = nodeCenter(target);

      if (edge.source === edge.target) {
        const x = sourceCenter.x + NODE_W / 2 - 18;
        const y = sourceCenter.y - NODE_H / 4;
        return `M ${x} ${y} C ${x + 56} ${y - 62}, ${x + 58} ${y + 62}, ${x - 10} ${y + 40}`;
      }

      const startX = sourceCenter.x + NODE_W / 2;
      const endX = targetCenter.x - NODE_W / 2;
      const startY = sourceCenter.y + (edge.role === "fallthrough" ? 11 : -11);
      const endY = targetCenter.y;
      const deltaX = Math.max(46, (endX - startX) * 0.48);
      return `M ${startX} ${startY} C ${startX + deltaX} ${startY}, ${endX - deltaX} ${endY}, ${endX} ${endY}`;
    }

	    function renderGraph() {
	      const fn = currentFunction();
	      const lookup = makeNodeLookup(fn);
	      graphRoot.innerHTML = "";

      const edgeGroup = document.createElementNS("http://www.w3.org/2000/svg", "g");
      edgeGroup.setAttribute("fill", "none");
      edgeGroup.setAttribute("stroke-linecap", "round");
      edgeGroup.setAttribute("stroke-linejoin", "round");

      fn.edges.forEach((edge) => {
        const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
	      const active = state.selectedNodeId && (edge.source === state.selectedNodeId || edge.target === state.selectedNodeId);
	      const inSelectedPath = state.selectedPathNodes.length > 1 && state.selectedPathNodes.some((nodeId, index) => index < state.selectedPathNodes.length - 1 && nodeId === edge.source && state.selectedPathNodes[index + 1] === edge.target);
	      path.setAttribute("d", makeEdgePath(edge, lookup));
	      path.setAttribute("stroke", inSelectedPath ? "var(--path-line)" : edgeColor(edge.role, active));
	      path.setAttribute("stroke-width", inSelectedPath ? "3.8" : (active ? "3.2" : "2.2"));
	      path.setAttribute("marker-end", inSelectedPath ? "url(#arrow-default)" : markerId(edge.role, active));
	      path.setAttribute("opacity", inSelectedPath ? "1" : (active || !state.selectedNodeId ? "0.95" : "0.42"));
	      edgeGroup.appendChild(path);
      });
      graphRoot.appendChild(edgeGroup);

	      const nodeGroup = document.createElementNS("http://www.w3.org/2000/svg", "g");
	      fn.nodes.forEach((node) => {
	        const group = document.createElementNS("http://www.w3.org/2000/svg", "g");
	        const highlightState = nodeHighlightState(node.id);
	        const visuals = nodeVisuals(highlightState);
	        const center = nodeCenter(node);
	        const inSelectedPathNode = state.selectedPathNodes.includes(node.id);

	        group.setAttribute("transform", `translate(${center.x} ${center.y})`);
	        group.style.cursor = "pointer";
	        group.dataset.nodeId = node.id;
	        if (highlightState === "muted" && !inSelectedPathNode) {
	          group.classList.add("node-muted");
	        }
	        group.addEventListener("pointerdown", (event) => {
	          event.stopPropagation();
	        });
        group.addEventListener("pointerup", (event) => {
          event.stopPropagation();
        });
	        group.addEventListener("click", (event) => {
	          event.stopPropagation();
	          navigateToNode(node.id, { center: false });
	        });

	        const rect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
	        rect.setAttribute("x", String(-NODE_W / 2));
	        rect.setAttribute("y", String(-NODE_H / 2));
        rect.setAttribute("width", String(NODE_W));
        rect.setAttribute("height", String(NODE_H));
        rect.setAttribute("rx", "18");
	        rect.setAttribute("fill", visuals.fill);
	        rect.setAttribute("stroke", visuals.stroke);
	        rect.setAttribute("stroke-width", visuals.strokeWidth);
	        if (inSelectedPathNode) {
	          rect.setAttribute("fill", "var(--path-fill)");
	          rect.setAttribute("stroke", "var(--path-stroke)");
	          rect.setAttribute("stroke-width", "3");
	        }
	        group.appendChild(rect);

        const title = document.createElementNS("http://www.w3.org/2000/svg", "text");
        title.setAttribute("x", "0");
        title.setAttribute("y", "-4");
        title.setAttribute("text-anchor", "middle");
        title.setAttribute("class", "node-label-id");
        title.setAttribute("fill", visuals.textFill);
        title.textContent = node.id;
        group.appendChild(title);

        const subtitle = document.createElementNS("http://www.w3.org/2000/svg", "text");
        subtitle.setAttribute("x", "0");
        subtitle.setAttribute("y", "18");
        subtitle.setAttribute("text-anchor", "middle");
        subtitle.setAttribute("class", "node-label-sub");
        subtitle.setAttribute("fill", visuals.subFill);
	        subtitle.textContent = `${node.instruction_count} instr | ${node.outgoing_count} out`;
	        group.appendChild(subtitle);

	        const pinGroup = document.createElementNS("http://www.w3.org/2000/svg", "g");
	        pinGroup.setAttribute("transform", `translate(${NODE_W / 2 - 18} ${-NODE_H / 2 + 18})`);
	        pinGroup.setAttribute("class", "node-pin-toggle");
	        pinGroup.addEventListener("pointerdown", (event) => {
	          event.stopPropagation();
	        });
	        pinGroup.addEventListener("pointerup", (event) => {
	          event.stopPropagation();
	        });
	        pinGroup.addEventListener("click", (event) => {
	          event.stopPropagation();
	          togglePinnedBlock(node.id);
	        });

	        const pinRect = document.createElementNS("http://www.w3.org/2000/svg", "rect");
	        pinRect.setAttribute("x", "-7");
	        pinRect.setAttribute("y", "-7");
	        pinRect.setAttribute("width", "14");
	        pinRect.setAttribute("height", "14");
	        pinRect.setAttribute("rx", "3");
	        pinRect.setAttribute("fill", "var(--block-pin-box)");
	        pinRect.setAttribute("stroke", "var(--block-pin-outline)");
	        pinRect.setAttribute("stroke-width", "1.2");
	        pinGroup.appendChild(pinRect);

	        if (isBlockPinned(node.id)) {
	          const pinCheck = document.createElementNS("http://www.w3.org/2000/svg", "path");
	          pinCheck.setAttribute("d", "M -3 0 L -0.5 3 L 4 -4");
	          pinCheck.setAttribute("fill", "none");
	          pinCheck.setAttribute("stroke", "var(--block-pin-check)");
	          pinCheck.setAttribute("stroke-width", "2");
	          pinCheck.setAttribute("stroke-linecap", "round");
	          pinCheck.setAttribute("stroke-linejoin", "round");
	          pinGroup.appendChild(pinCheck);
	        }

	        group.appendChild(pinGroup);

	        nodeGroup.appendChild(group);
	      });

      graphRoot.appendChild(nodeGroup);
      applyTransform();
    }

    function renderDetail() {
      const fn = currentFunction();
      const node = fn.nodes.find((item) => item.id === state.selectedNodeId) || fn.nodes[0];

      if (!node) {
        detailTitle.textContent = "No blocks";
        detailMeta.textContent = "The selected function does not contain any blocks.";
        detailLinks.innerHTML = "";
        detailCode.textContent = "";
        renderInstructionSearchPanel();
        return;
      }

      if (!state.selectedNodeId) {
        state.selectedNodeId = node.id;
      }

      detailTitle.textContent = node.id;
      detailMeta.innerHTML = [
        `<strong>Function:</strong> ${escapeHtml(fn.name)}`,
        `<strong>Instructions:</strong> ${node.instruction_count}`,
        `<strong>Outgoing edges:</strong> ${node.outgoing_count}`
      ].join(" | ");

      const adjacency = currentAdjacency();
      const predecessors = summarizeNeighborEdges(adjacency.incoming.get(node.id) || [], "source");
      const successors = summarizeNeighborEdges(adjacency.outgoing.get(node.id) || [], "target");
      detailLinks.innerHTML = "";
      detailLinks.appendChild(renderNeighborGroup("Predecessors", predecessors));
      detailLinks.appendChild(renderNeighborGroup("Successors", successors));
      detailCode.innerHTML = renderCodeHtml(node.code);
      renderInstructionSearchPanel();
    }

    function fitGraph() {
      const fn = currentFunction();
      const bounds = fn.bounds;
      const width = graphSvg.clientWidth || 1200;
      const height = graphSvg.clientHeight || 900;
      const graphWidth = Math.max(240, bounds.max_x - bounds.min_x);
      const graphHeight = Math.max(240, bounds.max_y - bounds.min_y);
      const scale = Math.min(width / (graphWidth + 120), height / (graphHeight + 120));
      state.zoom = Math.max(0.24, Math.min(scale, 1.3));
      state.panX = (width - graphWidth * state.zoom) / 2 - bounds.min_x * state.zoom;
      state.panY = (height - graphHeight * state.zoom) / 2 - bounds.min_y * state.zoom;
      applyTransform();
    }

    function centerOnNode(nodeId) {
      const node = currentFunction().nodes.find((item) => item.id === nodeId);
      if (!node) {
        return false;
      }
      const width = graphSvg.clientWidth || 1200;
      const height = graphSvg.clientHeight || 900;
      state.panX = width / 2 - node.layout.x * state.zoom;
      state.panY = height / 2 - node.layout.y * state.zoom;
      applyTransform();
      return true;
    }

    function applyTransform() {
      graphRoot.setAttribute("transform", `translate(${state.panX} ${state.panY}) scale(${state.zoom})`);
    }

    function searchBlock() {
      const term = searchBox.value.trim().toLowerCase();
      if (!term) {
        return;
      }
      const match = currentFunction().nodes.find((node) => node.id.toLowerCase().includes(term));
      if (match) {
        navigateToNode(match.id);
      }
    }

	    function runInstructionSearch() {
	      state.instructionSearch = instrSearchBox.value.trim();
	      state.selectedSearchNodeId = null;
	      state.selectedSearchLineIndex = null;
	      syncInstructionSearchSelection();
	      if (state.selectedSearchNodeId) {
	        state.selectedNodeId = state.selectedSearchNodeId;
      }
      renderGraph();
      renderDetail();
      if (state.selectedNodeId) {
        centerOnNode(state.selectedNodeId);
      }
    }

	    function clearInstructionSearch() {
	      state.instructionSearch = "";
	      state.instructionResults = [];
	      state.selectedSearchNodeId = null;
	      state.selectedSearchLineIndex = null;
	      instrSearchBox.value = "";
	      instrSearchRegex.checked = false;
	      instrSearchOpcodeOnly.checked = false;
	      renderGraph();
	      renderDetail();
	    }

	    function resetPathResultsUI() {
	      clearPathResults();
	      pathSourceLabel.textContent = "First pinned search";
	      pathTargetLabel.textContent = "Second pinned search";
	      pathSummary.textContent = "Choose From and To from the pinned searches, then click Find Path.";
	      pathResults.innerHTML = "";
	    }

	    function populatePathSelectors() {
	      pathSourceSelect.innerHTML = "";
	      state.pinnedInstructionSearches.forEach((search) => {
	        const option = document.createElement("option");
	        option.value = searchKey(search);
	        option.textContent = `${search.query}${searchModeLabel(search)}`;
	        pathSourceSelect.appendChild(option);
	      });

	      pathTargetSelect.innerHTML = "";
	      state.pinnedInstructionSearches.forEach((search) => {
	        const option = document.createElement("option");
	        option.value = searchKey(search);
	        option.textContent = `${search.query}${searchModeLabel(search)}`;
	        pathTargetSelect.appendChild(option);
	      });

	      const keys = state.pinnedInstructionSearches.map((search) => searchKey(search));
	      state.pathSourceMode = keys.includes(state.pathSourceMode) ? state.pathSourceMode : (keys[0] || "");
	      state.pathTargetMode = keys.includes(state.pathTargetMode) ? state.pathTargetMode : (keys[1] || keys[0] || "");
	      if (state.pathSourceMode) {
	        pathSourceSelect.value = state.pathSourceMode;
	      }
	      if (state.pathTargetMode) {
	        pathTargetSelect.value = state.pathTargetMode;
	      }
	    }

	    function pinCurrentInstructionSearch() {
	      const search = currentSearchDescriptor();
	      if (!search.query.trim()) {
	        return;
	      }
	      const exists = state.pinnedInstructionSearches.some((item) => item.query === search.query && item.regex === search.regex && item.opcodeOnly === search.opcodeOnly);
	      if (!exists) {
	        state.pinnedInstructionSearches.push(search);
	        savePinnedSearches();
	      }
	      populatePathSelectors();
	      renderGraph();
	      renderDetail();
	    }

	    function swapPathEndpoints() {
	      const currentSource = state.pathSourceMode;
	      state.pathSourceMode = state.pathTargetMode;
	      state.pathTargetMode = currentSource;
	      if (state.pathSourceMode) {
	        pathSourceSelect.value = state.pathSourceMode;
	      }
	      if (state.pathTargetMode) {
	        pathTargetSelect.value = state.pathTargetMode;
	      }
	      resetPathResultsUI();
	    }

	    function openPipelineAnalysis() {
	      if (!pipelineAnalysisLoaded) {
	        pipelineAnalysisFrame.srcdoc = pipelineAnalysisHtml;
	        pipelineAnalysisLoaded = true;
	      }
	      pipelineAnalysisOverlay.classList.add("active");
	      pipelineAnalysisOverlay.setAttribute("aria-hidden", "false");
	      document.body.classList.add("analysis-open");
	    }

	    function closePipelineAnalysis() {
	      pipelineAnalysisOverlay.classList.remove("active");
	      pipelineAnalysisOverlay.setAttribute("aria-hidden", "true");
	      document.body.classList.remove("analysis-open");
	    }

    document.getElementById("fit-btn").addEventListener("click", fitGraph);
    document.getElementById("reset-btn").addEventListener("click", () => {
      state.zoom = 1;
      state.panX = 0;
      state.panY = 0;
      applyTransform();
    });
    document.getElementById("zoom-in-btn").addEventListener("click", () => {
      state.zoom = Math.min(4, state.zoom * 1.18);
      applyTransform();
    });
    document.getElementById("zoom-out-btn").addEventListener("click", () => {
      state.zoom = Math.max(0.12, state.zoom / 1.18);
      applyTransform();
    });
	    document.getElementById("search-btn").addEventListener("click", searchBlock);
	    document.getElementById("instr-search-btn").addEventListener("click", runInstructionSearch);
	    document.getElementById("instr-clear-btn").addEventListener("click", clearInstructionSearch);
	    document.getElementById("instr-pin-btn").addEventListener("click", pinCurrentInstructionSearch);
	    findPathBtn.addEventListener("click", findPinnedPaths);
	    pipelineAnalysisBtn.addEventListener("click", openPipelineAnalysis);
	    pipelineAnalysisCloseBtn.addEventListener("click", closePipelineAnalysis);
	    pipelineAnalysisOverlay.addEventListener("click", (event) => {
	      if (event.target === pipelineAnalysisOverlay) {
	        closePipelineAnalysis();
	      }
	    });
	    pathSwapBtn.addEventListener("click", swapPathEndpoints);
	    detailTabInspect.addEventListener("click", () => setRightTab("inspect"));
	    detailTabCode.addEventListener("click", () => setRightTab("code"));
	    pathSourceSelect.addEventListener("change", () => {
	      state.pathSourceMode = pathSourceSelect.value;
	      resetPathResultsUI();
	    });
	    pathTargetSelect.addEventListener("change", () => {
	      state.pathTargetMode = pathTargetSelect.value;
	      resetPathResultsUI();
	    });
	    focusModeSelect.addEventListener("change", () => {
	      state.focusMode = focusModeSelect.value;
	      saveFocusMode();
	      renderGraph();
	    });
	    focusPinnedOnly.addEventListener("change", () => {
	      state.focusPinnedOnly = focusPinnedOnly.checked;
	      saveFocusPinnedOnly();
	      renderGraph();
	    });
    searchBox.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        searchBlock();
      }
    });
    instrSearchBox.addEventListener("keydown", (event) => {
      if (event.key === "Enter") {
        runInstructionSearch();
      }
    });

    graphSvg.addEventListener("wheel", (event) => {
      event.preventDefault();
      const rect = graphSvg.getBoundingClientRect();
      const px = event.clientX - rect.left;
      const py = event.clientY - rect.top;
      const worldX = (px - state.panX) / state.zoom;
      const worldY = (py - state.panY) / state.zoom;
      const factor = event.deltaY < 0 ? 1.12 : 1 / 1.12;
      const nextZoom = Math.max(0.12, Math.min(4, state.zoom * factor));
      state.panX = px - worldX * nextZoom;
      state.panY = py - worldY * nextZoom;
      state.zoom = nextZoom;
      applyTransform();
    }, { passive: false });

    graphSvg.addEventListener("pointerdown", (event) => {
      if (event.target.closest && event.target.closest("[data-node-id]")) {
        return;
      }
      state.dragging = true;
      state.dragMoved = false;
      state.dragStartX = event.clientX;
      state.dragStartY = event.clientY;
      state.dragPanX = state.panX;
      state.dragPanY = state.panY;
      graphSvg.classList.add("dragging");
      graphSvg.setPointerCapture(event.pointerId);
    });

    graphSvg.addEventListener("pointermove", (event) => {
      if (!state.dragging) {
        return;
      }
      if (Math.abs(event.clientX - state.dragStartX) > 3 || Math.abs(event.clientY - state.dragStartY) > 3) {
        state.dragMoved = true;
      }
      state.panX = state.dragPanX + (event.clientX - state.dragStartX);
      state.panY = state.dragPanY + (event.clientY - state.dragStartY);
      applyTransform();
    });

    graphSvg.addEventListener("pointerup", (event) => {
      if (!state.dragging) {
        return;
      }
      state.dragging = false;
      graphSvg.classList.remove("dragging");
      graphSvg.releasePointerCapture(event.pointerId);
    });

    window.addEventListener("resize", () => {
      fitGraph();
    });
	    window.addEventListener("keydown", (event) => {
	      if (event.key === "Escape" && pipelineAnalysisOverlay.classList.contains("active")) {
	        closePipelineAnalysis();
	      }
	    });

	    state.selectedNodeId = data.functions[0] ? (data.functions[0].entry_node_id || (data.functions[0].nodes[0] && data.functions[0].nodes[0].id)) : null;
	    state.pinnedInstructionSearches = loadPinnedSearches();
	    state.pinnedBlocks = loadPinnedBlocks();
	    state.focusMode = loadFocusMode();
	    state.focusPinnedOnly = loadFocusPinnedOnly();
	    state.rightTab = loadRightTab();
	    focusModeSelect.value = state.focusMode;
	    focusPinnedOnly.checked = state.focusPinnedOnly;
	    renderFunctionTabs();
	    populatePathSelectors();
	    renderStats();
	    renderRightTab();
	    renderGraph();
	    renderDetail();
	    resetPathResultsUI();
	    fitGraph();
  </script>
</body>
</html>
"""


def decode_label_text(text: str) -> str:
    text = text.replace("\\l", "\n")
    text = re.sub(r"\\(.)", r"\1", text)
    return text.strip()


def split_record_sections(raw_label: str) -> list[tuple[str, str]]:
    label = raw_label.strip()
    if label.startswith("{") and label.endswith("}"):
        label = label[1:-1]

    sections: list[tuple[str, str]] = []
    current_port = "entry"
    current_start = len("<entry>") if label.startswith("<entry>") else 0

    for match in re.finditer(r"\|<([^>]+)>", label):
        sections.append((current_port, label[current_start:match.start()]))
        current_port = match.group(1)
        current_start = match.end()

    sections.append((current_port, label[current_start:]))
    return sections


def parse_node(node_id: str, raw_label: str) -> dict:
    sections = split_record_sections(raw_label)
    decoded_sections = []
    for port, text in sections:
        decoded = decode_label_text(text)
        if decoded:
            decoded_sections.append({"port": port, "text": decoded})

    code = "\n".join(section["text"] for section in decoded_sections).strip()
    instruction_count = sum(1 for line in code.splitlines() if OFFSET_RE.match(line))

    return {
        "id": node_id,
        "raw_label": raw_label,
        "sections": decoded_sections,
        "code": code,
        "instruction_count": instruction_count,
        "layout": {"x": 0, "y": 0},
        "outgoing_count": 0,
    }


def parse_label_blob(blob: str) -> str | None:
    text = blob.strip()
    match = LABEL_RE.match(text)
    if match is not None:
        return match.group(1)

    prefix = '[label="'
    if text.startswith(prefix) and text.endswith('"]'):
        return text[len(prefix) : -2]
    if text.startswith(prefix) and text.endswith('"];'):
        return text[len(prefix) : -3]
    return None


def is_complete_label_line(text: str) -> bool:
    stripped = text.strip()
    return stripped.endswith('"]') or stripped.endswith('"];')


def parse_dot_graph(dot_text: str) -> list[dict]:
    functions: list[dict] = []
    current_function: dict | None = None
    pending_node_id: str | None = None
    collecting_label = False
    label_lines: list[str] = []

    for raw_line in dot_text.splitlines():
        line = raw_line.rstrip()
        stripped = line.strip()
        if not stripped:
            continue

        cluster_match = CLUSTER_RE.match(stripped)
        if cluster_match:
            current_function = {
                "name": cluster_match.group(1),
                "nodes": [],
                "edges": [],
                "bounds": {"min_x": 0, "max_x": 0, "min_y": 0, "max_y": 0},
                "entry_node_id": None,
            }
            functions.append(current_function)
            pending_node_id = None
            collecting_label = False
            label_lines = []
            continue

        if current_function is None:
            continue

        if stripped == "}":
            current_function = None
            pending_node_id = None
            collecting_label = False
            label_lines = []
            continue

        if collecting_label:
            label_lines.append(stripped)
            if is_complete_label_line(stripped):
                label_match = parse_label_blob("".join(label_lines))
                if label_match is None:
                    raise ValueError(f"failed to parse label for node {pending_node_id}")
                current_function["nodes"].append(parse_node(pending_node_id, label_match))
                pending_node_id = None
                collecting_label = False
                label_lines = []
            continue

        edge_match = EDGE_RE.match(stripped)
        if edge_match:
            source_port = edge_match.group(2)
            role = "default"
            if edge_match.group(1) == edge_match.group(3):
                role = "loop"
            elif source_port.endswith(":e"):
                role = "taken"
            elif source_port.endswith(":s"):
                role = "fallthrough"

            current_function["edges"].append(
                {
                    "source": edge_match.group(1),
                    "source_port": source_port,
                    "target": edge_match.group(3),
                    "target_port": edge_match.group(4),
                    "style": edge_match.group(5),
                    "role": role,
                }
            )
            continue

        node_match = NODE_ID_RE.match(stripped)
        if node_match:
            pending_node_id = node_match.group(1)
            continue

        if pending_node_id is not None and stripped.startswith("[label="):
            label_lines = [stripped]
            collecting_label = True
            if is_complete_label_line(stripped):
                label_match = parse_label_blob("".join(label_lines))
                if label_match is None:
                    raise ValueError(f"failed to parse label for node {pending_node_id}")
                current_function["nodes"].append(parse_node(pending_node_id, label_match))
                pending_node_id = None
                collecting_label = False
                label_lines = []
            continue

    for function in functions:
        finalize_function(function)

    return functions


def finalize_function(function: dict) -> None:
    node_lookup = {node["id"]: node for node in function["nodes"]}
    if not function["nodes"]:
        function["entry_node_id"] = None
        return

    function["entry_node_id"] = function["nodes"][0]["id"]

    outgoing = defaultdict(list)
    incoming = defaultdict(list)
    for edge in function["edges"]:
        outgoing[edge["source"]].append(edge)
        incoming[edge["target"]].append(edge["source"])

    for node in function["nodes"]:
        node["outgoing_count"] = len(outgoing.get(node["id"], []))

    entry_id = function["entry_node_id"]
    levels = assign_levels(entry_id, function["nodes"], outgoing)
    positions = assign_positions(function["nodes"], incoming, levels)

    min_x = None
    min_y = None
    max_x = None
    max_y = None

    for node in function["nodes"]:
        pos = positions[node["id"]]
        node["layout"] = pos
        node_min_x = pos["x"] - 120
        node_max_x = pos["x"] + 120
        node_min_y = pos["y"] - 60
        node_max_y = pos["y"] + 60
        min_x = node_min_x if min_x is None else min(min_x, node_min_x)
        min_y = node_min_y if min_y is None else min(min_y, node_min_y)
        max_x = node_max_x if max_x is None else max(max_x, node_max_x)
        max_y = node_max_y if max_y is None else max(max_y, node_max_y)

    function["bounds"] = {
        "min_x": min_x if min_x is not None else 0,
        "min_y": min_y if min_y is not None else 0,
        "max_x": max_x if max_x is not None else 0,
        "max_y": max_y if max_y is not None else 0,
    }


def assign_levels(entry_id: str, nodes: list[dict], outgoing: dict[str, list[dict]]) -> dict[str, int]:
    level = {entry_id: 0}
    queue = deque([entry_id])

    while queue:
        source = queue.popleft()
        for edge in outgoing.get(source, []):
            target = edge["target"]
            candidate = level[source] if target == source else level[source] + 1
            if target not in level or candidate < level[target]:
                level[target] = candidate
                queue.append(target)

    next_level = max(level.values(), default=-1) + 1
    for node in nodes:
        if node["id"] not in level:
            level[node["id"]] = next_level
            next_level += 1

    return level


def assign_positions(
    nodes: list[dict], incoming: dict[str, list[str]], levels: dict[str, int]
) -> dict[str, dict[str, float]]:
    layers = defaultdict(list)
    node_index = {node["id"]: index for index, node in enumerate(nodes)}

    for node in nodes:
        layers[levels[node["id"]]].append(node["id"])

    ordered_layers: dict[int, list[str]] = {}
    row_lookup: dict[str, int] = {}

    for depth in sorted(layers):
        layer_nodes = list(layers[depth])
        if depth > 0:
            layer_nodes.sort(
                key=lambda node_id: (
                    average_parent_row(node_id, incoming, row_lookup),
                    node_index[node_id],
                )
            )
        ordered_layers[depth] = layer_nodes
        for row, node_id in enumerate(layer_nodes):
            row_lookup[node_id] = row

    positions: dict[str, dict[str, float]] = {}
    for depth in sorted(ordered_layers):
        for row, node_id in enumerate(ordered_layers[depth]):
            positions[node_id] = {
                "x": 160 + depth * 300,
                "y": 90 + row * 110,
            }
    return positions


def average_parent_row(
    node_id: str, incoming: dict[str, list[str]], row_lookup: dict[str, int]
) -> float:
    parents = [row_lookup[parent] for parent in incoming.get(node_id, []) if parent in row_lookup]
    if not parents:
        return float("inf")
    return sum(parents) / len(parents)


def run_nvdisasm(
    cubin_path: Path, nvdisasm_path: str, function_indices: list[int] | None
) -> str:
    command = [nvdisasm_path, "-bbcfg", "-poff"]
    if function_indices:
        command.extend(["-fun", ",".join(str(index) for index in function_indices)])
    command.append(str(cubin_path))

    try:
        completed = subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(f"nvdisasm was not found: {nvdisasm_path}") from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(exc.stderr.strip() or exc.stdout.strip() or str(exc)) from exc

    return completed.stdout


def build_html_document(data: dict, pipeline_analysis_html: str) -> str:
    safe_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    safe_pipeline_analysis_json = json.dumps(
        pipeline_analysis_html, ensure_ascii=False
    ).replace("</", "<\\/")
    return (
        HTML_TEMPLATE.replace("__TITLE__", data["title"])
        .replace("__DATA_JSON__", safe_json)
        .replace("__PIPELINE_ANALYSIS_JSON__", safe_pipeline_analysis_json)
    )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Generate a reusable single-file HTML viewer for nvdisasm basic-block CFG output."
    )
    parser.add_argument("input", help="Input cubin file or a saved nvdisasm DOT file.")
    parser.add_argument("output", help="Output HTML file.")
    parser.add_argument(
        "--input-format",
        choices=["auto", "cubin", "dot"],
        default="auto",
        help="How to interpret the input path.",
    )
    parser.add_argument(
        "--title",
        default=None,
        help="Title shown in the generated HTML. Defaults to the input filename.",
    )
    parser.add_argument(
        "--nvdisasm",
        default="nvdisasm",
        help="Path to nvdisasm. Used when the input format is cubin.",
    )
    parser.add_argument(
        "--function-index",
        dest="function_indices",
        action="append",
        type=int,
        default=None,
        help="Optional CUDA function index filter passed through to nvdisasm. Repeatable.",
    )
    parser.add_argument(
        "--save-dot",
        default=None,
        help="Optional path to save the raw nvdisasm DOT output.",
    )
    return parser.parse_args()


def infer_input_format(path: Path, explicit: str) -> str:
    if explicit != "auto":
        return explicit
    if path.suffix.lower() == ".dot":
        return "dot"
    return "cubin"


def relativize_path(path: Path, base_dir: Path) -> str:
    return Path(os.path.relpath(path, start=base_dir)).as_posix()


def main() -> int:
    args = parse_args()
    input_path = Path(args.input).expanduser().resolve()
    output_path = Path(args.output).expanduser().resolve()
    output_base_dir = output_path.parent

    if not input_path.exists():
        print(f"error: input path does not exist: {input_path}", file=sys.stderr)
        return 1

    input_format = infer_input_format(input_path, args.input_format)
    if input_format == "cubin":
        dot_text = run_nvdisasm(input_path, args.nvdisasm, args.function_indices)
        nvdisasm_resolved = Path(args.nvdisasm).expanduser()
        if nvdisasm_resolved.is_absolute():
            resolved_nvdisasm = nvdisasm_resolved.resolve()
            nvdisasm_path = relativize_path(resolved_nvdisasm, output_base_dir)
        else:
            nvdisasm_path = args.nvdisasm
        if args.save_dot:
            save_dot_path = Path(args.save_dot).expanduser().resolve()
            save_dot_path.parent.mkdir(parents=True, exist_ok=True)
            save_dot_path.write_text(dot_text, encoding="utf-8")
    else:
        dot_text = input_path.read_text(encoding="utf-8")
        nvdisasm_path = "dot-input"

    functions = parse_dot_graph(dot_text)
    title = args.title or f"{input_path.name} CFG"
    generated_at = subprocess.run(
        ["date", "+%Y-%m-%d %H:%M:%S %z"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    data = {
        "title": title,
        "source_path": relativize_path(input_path, output_base_dir),
        "generated_at": generated_at,
        "nvdisasm_path": nvdisasm_path,
        "functions": functions,
    }
    pipeline_analysis_html = build_pipeline_report_html(
        title=title,
        source_path=relativize_path(input_path, output_base_dir),
        generated_at=generated_at,
        nvdisasm_path=nvdisasm_path,
        viewer_path=None,
        functions=functions,
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(build_html_document(data, pipeline_analysis_html), encoding="utf-8")

    print(f"wrote {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
