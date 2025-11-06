from __future__ import annotations

import streamlit as st


def tooltip(key: str, text: str):
    st.markdown(f"""
    <style>
    .tooltip-{key} {{
        position: relative;
        display: inline-block;
        cursor: help;
        color: #6c757d;
        font-size: 0.9em;
        margin-left: 0.25em;
    }}
    .tooltip-{key} .tooltiptext {{
        visibility: hidden;
        width: 240px;
        background-color: #333;
        color: #fff;
        text-align: left;
        border-radius: 6px;
        padding: 8px;
        position: absolute;
        z-index: 1;
        bottom: 125%;
        left: 50%;
        margin-left: -120px;
        opacity: 0;
        transition: opacity 0.3s;
        font-size: 0.85em;
        line-height: 1.4;
    }}
    .tooltip-{key}:hover .tooltiptext {{
        visibility: visible;
        opacity: 1;
    }}
    </style>
    <span class="tooltip-{key}">❓<span class="tooltiptext">{text}</span></span>
    """, unsafe_allow_html=True)


def input_with_tooltip(label: str, key: str, tooltip_text: str, **kwargs):
    cols = st.columns([1, 0.08])
    with cols[0]:
        widget = st.text_input(label, key=key, **kwargs) if "type" in kwargs and kwargs["type"] == "default" else st.number_input(label, key=key, **kwargs)
    with cols[1]:
        tooltip(key, tooltip_text)
    return widget
