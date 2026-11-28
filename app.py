"""FoodStar's mobile-friendly Streamlit application."""

from __future__ import annotations

import hashlib
import logging
from collections import defaultdict
from html import escape

import streamlit as st

from foodstar.db import (
    FeedbackStore,
    PersistenceConfigurationError,
    PersistenceError,
    initialize_database,
)
from foodstar.images import preview_uri
from foodstar.models import CustomerInfo, MenuItem
from foodstar.ocr import (
    OCRProcessingError,
    OCRUnavailableError,
    extract_menu,
    parse_menu_text,
)
from foodstar.validation import FeedbackValidationError, rating_label, validate_feedback

LOGGER = logging.getLogger(__name__)

SAMPLE_MENU = """Starters
Chicken Wings
Veg Spring Roll

Main Course
Butter Chicken
Paneer Butter Masala

Desserts
Gulab Jamun
Ice Cream"""

PAGE_CSS = """
<style>
    :root {
        --fs-ink: #211d1a;
        --fs-muted: #726962;
        --fs-faint: #a49a92;
        --fs-coral: #f15a2a;
        --fs-coral-dark: #d9471d;
        --fs-orange: #ff8a3d;
        --fs-gold: #f6bd45;
        --fs-cream: #fff7ef;
        --fs-paper: rgba(255, 255, 255, .86);
        --fs-line: rgba(101, 74, 56, .13);
        --fs-green: #26856b;
        --fs-shadow: 0 24px 70px rgba(83, 48, 27, .10);
        --fs-shadow-soft: 0 12px 32px rgba(83, 48, 27, .07);
    }

    html { scroll-behavior: smooth; }

    body,
    [class*="css"] {
        font-family: Inter, Manrope, "Segoe UI", sans-serif;
    }

    .stApp {
        color: var(--fs-ink);
        background:
            radial-gradient(circle at 8% 3%, rgba(255, 179, 118, .28), transparent 28rem),
            radial-gradient(circle at 94% 22%, rgba(246, 189, 69, .17), transparent 25rem),
            linear-gradient(155deg, #fffdf9 0%, #fff8f2 48%, #fffdfb 100%);
        background-attachment: fixed;
    }

    .stApp::before {
        position: fixed;
        inset: 0;
        z-index: 0;
        pointer-events: none;
        content: "";
        opacity: .22;
        background-image: radial-gradient(rgba(105, 76, 57, .16) .7px, transparent .7px);
        background-size: 20px 20px;
        mask-image: linear-gradient(to bottom, black, transparent 78%);
    }

    header[data-testid="stHeader"] {
        background: transparent;
    }

    .block-container {
        position: relative;
        z-index: 1;
        max-width: 820px;
        padding: 1.5rem 1.25rem 5rem;
    }

    h1, h2, h3, p { letter-spacing: -.015em; }

    .foodstar-hero {
        position: relative;
        isolation: isolate;
        min-height: 330px;
        padding: clamp(1.6rem, 5vw, 3rem);
        overflow: hidden;
        color: #fff;
        border: 1px solid rgba(255, 255, 255, .16);
        border-radius: 32px;
        background:
            linear-gradient(125deg, rgba(29, 23, 20, .98), rgba(67, 36, 24, .95) 58%, rgba(116, 48, 25, .92));
        box-shadow: 0 30px 80px rgba(67, 35, 20, .24);
        animation: fs-hero-enter .8s cubic-bezier(.2, .8, .2, 1) both;
    }

    .foodstar-hero::after {
        position: absolute;
        inset: 0;
        z-index: -1;
        content: "";
        opacity: .12;
        background-image:
            linear-gradient(110deg, transparent 0 48%, rgba(255,255,255,.16) 49% 50%, transparent 51%),
            radial-gradient(circle at center, rgba(255,255,255,.32) 1px, transparent 1.5px);
        background-size: 170px 100%, 26px 26px;
    }

    .hero-orb {
        position: absolute;
        z-index: -1;
        border-radius: 999px;
        filter: blur(4px);
        opacity: .76;
        animation: fs-orb-float 8s ease-in-out infinite alternate;
    }

    .hero-orb-one {
        width: 230px;
        height: 230px;
        top: -95px;
        right: -45px;
        background: radial-gradient(circle at 35% 35%, #ffb24d, #ef5527 58%, transparent 72%);
    }

    .hero-orb-two {
        width: 155px;
        height: 155px;
        right: 18%;
        bottom: -105px;
        opacity: .36;
        background: #f7c45d;
        animation-delay: -3s;
    }

    .foodstar-hero-content {
        position: relative;
        z-index: 2;
        max-width: 590px;
    }

    .brand-lockup {
        display: flex;
        align-items: center;
        gap: .7rem;
        margin-bottom: 1.2rem;
        animation: fs-fade-up .65s .15s ease both;
    }

    .brand-mark {
        display: grid;
        width: 38px;
        height: 38px;
        place-items: center;
        color: #2b2019;
        border: 1px solid rgba(255,255,255,.6);
        border-radius: 12px;
        background: linear-gradient(145deg, #ffd47a, #ff8d42);
        box-shadow: 0 8px 22px rgba(242, 91, 42, .35);
        animation: fs-star-breathe 3.6s ease-in-out infinite;
    }

    .brand-mark span {
        display: block;
        font-size: 1.2rem;
        animation: fs-star-turn 10s linear infinite;
    }

    .brand-eyebrow {
        color: rgba(255,255,255,.72);
        font-size: .72rem;
        font-weight: 750;
        letter-spacing: .15em;
        text-transform: uppercase;
    }

    .foodstar-brand {
        margin: 0;
        color: #fff;
        font-size: clamp(3.05rem, 11vw, 5.3rem);
        font-weight: 850;
        line-height: .88;
        letter-spacing: -.075em;
        animation: fs-fade-up .7s .22s ease both;
    }

    .foodstar-brand span {
        color: transparent;
        background: linear-gradient(100deg, #fff 5%, #ffd787 42%, #ff9354 66%, #fff 94%);
        background-size: 220% auto;
        background-clip: text;
        -webkit-background-clip: text;
        animation: fs-text-shimmer 5.5s linear infinite;
    }

    .foodstar-tagline {
        max-width: 470px;
        margin: 1.05rem 0 1.35rem;
        color: rgba(255,255,255,.74);
        font-size: clamp(.96rem, 2vw, 1.08rem);
        line-height: 1.65;
        animation: fs-fade-up .7s .3s ease both;
    }

    .hero-flow {
        display: flex;
        flex-wrap: wrap;
        gap: .55rem;
    }

    .hero-pill {
        display: inline-flex;
        align-items: center;
        gap: .45rem;
        padding: .5rem .72rem;
        color: rgba(255,255,255,.82);
        font-size: .76rem;
        font-weight: 650;
        border: 1px solid rgba(255,255,255,.14);
        border-radius: 999px;
        background: rgba(255,255,255,.075);
        backdrop-filter: blur(8px);
        animation: fs-fade-up .6s ease both;
    }

    .hero-pill:nth-child(1) { animation-delay: .38s; }
    .hero-pill:nth-child(2) { animation-delay: .45s; }
    .hero-pill:nth-child(3) { animation-delay: .52s; }

    .hero-pill b {
        color: #ffc36d;
        font-size: .66rem;
        letter-spacing: .08em;
    }

    .hero-score {
        position: absolute;
        top: 2.2rem;
        right: 2.2rem;
        z-index: 2;
        display: grid;
        width: 106px;
        height: 106px;
        place-content: center;
        text-align: center;
        border: 1px solid rgba(255,255,255,.22);
        border-radius: 50%;
        background: rgba(255,255,255,.08);
        box-shadow: inset 0 0 0 8px rgba(255,255,255,.025), 0 18px 38px rgba(0,0,0,.16);
        backdrop-filter: blur(10px);
        animation: fs-score-float 4s ease-in-out infinite;
    }

    .hero-score strong {
        color: #ffd172;
        font-size: 1.65rem;
        line-height: 1;
    }

    .hero-score small {
        max-width: 70px;
        margin-top: .3rem;
        color: rgba(255,255,255,.62);
        font-size: .58rem;
        line-height: 1.25;
        letter-spacing: .09em;
        text-transform: uppercase;
    }

    .trust-strip {
        display: flex;
        justify-content: center;
        gap: .7rem 1.5rem;
        flex-wrap: wrap;
        margin: .9rem .5rem 1.6rem;
        color: var(--fs-muted);
        font-size: .72rem;
        font-weight: 650;
        animation: fs-fade-up .6s .55s ease both;
    }

    .trust-item {
        display: inline-flex;
        align-items: center;
        gap: .4rem;
    }

    .trust-dot {
        width: 6px;
        height: 6px;
        border-radius: 50%;
        background: linear-gradient(135deg, var(--fs-coral), var(--fs-gold));
        box-shadow: 0 0 0 4px rgba(241,90,42,.09);
    }

    .journey-shell {
        display: grid;
        grid-template-columns: 1fr auto 1fr auto 1fr;
        align-items: center;
        margin: 0 0 1.25rem;
        padding: .85rem 1rem;
        border: 1px solid var(--fs-line);
        border-radius: 20px;
        background: rgba(255,255,255,.62);
        box-shadow: 0 9px 26px rgba(75,48,31,.05);
        backdrop-filter: blur(12px);
        animation: fs-fade-up .55s .12s ease both;
    }

    .journey-step {
        display: flex;
        align-items: center;
        justify-content: center;
        gap: .58rem;
        min-width: 0;
        color: var(--fs-faint);
        transition: color .35s ease;
    }

    .journey-number {
        display: grid;
        flex: 0 0 29px;
        width: 29px;
        height: 29px;
        place-items: center;
        font-size: .65rem;
        font-weight: 800;
        border: 1px solid rgba(112,96,83,.18);
        border-radius: 10px;
        background: rgba(255,255,255,.82);
        transition: transform .35s ease, background .35s ease, box-shadow .35s ease;
    }

    .journey-copy { min-width: 0; }
    .journey-copy strong {
        display: block;
        overflow: hidden;
        font-size: .71rem;
        line-height: 1.2;
        text-overflow: ellipsis;
        white-space: nowrap;
    }
    .journey-copy small {
        display: block;
        margin-top: .1rem;
        overflow: hidden;
        font-size: .59rem;
        font-weight: 550;
        text-overflow: ellipsis;
        white-space: nowrap;
    }

    .journey-step.active { color: var(--fs-ink); }
    .journey-step.active .journey-number {
        color: #fff;
        border-color: transparent;
        background: linear-gradient(145deg, var(--fs-coral), var(--fs-orange));
        box-shadow: 0 7px 18px rgba(241,90,42,.28);
        transform: translateY(-2px) scale(1.05);
        animation: fs-step-pulse 2.5s ease-in-out infinite;
    }

    .journey-step.done { color: var(--fs-green); }
    .journey-step.done .journey-number {
        color: #fff;
        border-color: transparent;
        background: var(--fs-green);
    }

    .journey-line {
        width: clamp(12px, 3vw, 32px);
        height: 1px;
        background: rgba(100,79,65,.15);
        transition: background .35s ease;
    }
    .journey-line.done {
        background: linear-gradient(90deg, var(--fs-green), #8ccdbb);
    }

    .st-key-menu-card,
    .st-key-selection-card,
    .st-key-feedback-card,
    .st-key-success-card {
        position: relative;
        margin-top: .5rem;
        padding: clamp(1.15rem, 4vw, 2rem);
        overflow: hidden;
        border: 1px solid var(--fs-line);
        border-radius: 28px;
        background: var(--fs-paper);
        box-shadow: var(--fs-shadow);
        backdrop-filter: blur(18px);
        animation: fs-card-enter .65s cubic-bezier(.2,.8,.2,1) both;
    }

    .st-key-selection-card { animation-delay: .05s; }
    .st-key-feedback-card { animation-delay: .08s; }

    .st-key-menu-card::before,
    .st-key-selection-card::before,
    .st-key-feedback-card::before,
    .st-key-success-card::before {
        position: absolute;
        top: 0;
        left: 12%;
        width: 76%;
        height: 2px;
        content: "";
        background: linear-gradient(90deg, transparent, rgba(241,90,42,.65), transparent);
    }

    .section-bridge {
        display: grid;
        height: 58px;
        place-items: center;
    }
    .section-bridge span {
        width: 1px;
        height: 28px;
        background: linear-gradient(to bottom, rgba(241,90,42,.08), rgba(241,90,42,.48), rgba(241,90,42,.08));
    }

    .section-intro {
        display: flex;
        align-items: flex-start;
        gap: .9rem;
        margin-bottom: 1.25rem;
    }

    .section-index {
        display: grid;
        flex: 0 0 42px;
        width: 42px;
        height: 42px;
        place-items: center;
        color: var(--fs-coral-dark);
        font-size: .73rem;
        font-weight: 850;
        letter-spacing: .05em;
        border: 1px solid rgba(241,90,42,.18);
        border-radius: 14px;
        background: linear-gradient(145deg, #fff2e8, #fff9f4);
        box-shadow: 0 8px 18px rgba(241,90,42,.10);
    }

    .section-copy { min-width: 0; }
    .section-eyebrow {
        display: block;
        margin-bottom: .22rem;
        color: var(--fs-coral);
        font-size: .67rem;
        font-weight: 800;
        letter-spacing: .14em;
        text-transform: uppercase;
    }
    .section-title {
        margin: 0;
        color: var(--fs-ink);
        font-size: clamp(1.35rem, 4vw, 1.8rem);
        font-weight: 790;
        line-height: 1.12;
    }
    .section-description {
        margin: .38rem 0 0;
        color: var(--fs-muted);
        font-size: .85rem;
        line-height: 1.55;
    }

    .upload-note {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: .75rem;
        margin: -.25rem 0 .62rem;
        color: var(--fs-faint);
        font-size: .66rem;
        font-weight: 650;
        letter-spacing: .035em;
    }

    [data-testid="stFileUploaderDropzone"] {
        padding: 1.25rem !important;
        border: 1.5px dashed rgba(241,90,42,.34) !important;
        border-radius: 20px !important;
        background:
            radial-gradient(circle at 80% 10%, rgba(246,189,69,.12), transparent 35%),
            linear-gradient(145deg, rgba(255,248,242,.92), rgba(255,255,255,.9)) !important;
        transition: transform .3s ease, border-color .3s ease, box-shadow .3s ease !important;
    }
    [data-testid="stFileUploaderDropzone"]:hover {
        border-color: var(--fs-coral) !important;
        box-shadow: 0 12px 30px rgba(241,90,42,.10);
        transform: translateY(-2px);
    }
    [data-testid="stFileUploaderDropzone"] button {
        color: var(--fs-coral-dark) !important;
        border-color: rgba(241,90,42,.24) !important;
        border-radius: 12px !important;
        background: #fff !important;
    }
    [data-testid="stFileUploaderDropzone"] small { color: var(--fs-faint) !important; }

    [data-testid="stImage"] {
        margin-top: .35rem;
        animation: fs-image-reveal .55s ease both;
    }
    [data-testid="stImage"] img {
        max-height: 430px;
        object-fit: contain;
        background-color: var(--fs-paper);
        border: 1px solid rgba(98,70,53,.10);
        border-radius: 20px;
        box-shadow: var(--fs-shadow-soft);
    }
    [data-testid="stImageCaption"] { color: var(--fs-faint); }

    .image-ready {
        display: flex;
        align-items: center;
        gap: .6rem;
        margin: .15rem 0 .75rem;
        padding: .62rem .72rem;
        color: var(--fs-green);
        font-size: .72rem;
        font-weight: 700;
        border-radius: 12px;
        background: rgba(38,133,107,.075);
    }
    .image-ready-check {
        display: grid;
        width: 20px;
        height: 20px;
        place-items: center;
        color: #fff;
        border-radius: 7px;
        background: var(--fs-green);
        animation: fs-check-pop .45s ease both;
    }
    .image-ready-name {
        overflow: hidden;
        color: var(--fs-muted);
        font-weight: 550;
        text-overflow: ellipsis;
        white-space: nowrap;
    }

    div.stButton > button,
    div[data-testid="stFormSubmitButton"] > button {
        position: relative;
        min-height: 2.85rem;
        overflow: hidden;
        font-weight: 750;
        border-radius: 14px;
        transition: transform .22s ease, box-shadow .22s ease, border-color .22s ease;
    }
    div.stButton > button::before,
    div[data-testid="stFormSubmitButton"] > button::before {
        position: absolute;
        inset: 0;
        content: "";
        pointer-events: none;
        background: linear-gradient(110deg, transparent 20%, rgba(255,255,255,.3) 48%, transparent 76%);
        transform: translateX(-130%);
        transition: transform .65s ease;
    }
    div.stButton > button:hover::before,
    div[data-testid="stFormSubmitButton"] > button:hover::before {
        transform: translateX(130%);
    }
    div.stButton > button:hover,
    div[data-testid="stFormSubmitButton"] > button:hover {
        transform: translateY(-2px);
        box-shadow: 0 12px 26px rgba(74,44,27,.13);
    }
    button[data-testid="stBaseButton-primary"] {
        color: #fff !important;
        border-color: transparent !important;
        background: linear-gradient(110deg, var(--fs-coral-dark), var(--fs-coral) 48%, var(--fs-orange)) !important;
        box-shadow: 0 10px 24px rgba(241,90,42,.24);
    }
    button[data-testid="stBaseButton-secondary"] {
        color: var(--fs-ink);
        border-color: rgba(105,80,64,.18);
        background: rgba(255,255,255,.8);
    }
    button:focus-visible,
    input:focus-visible,
    textarea:focus-visible {
        outline: 3px solid rgba(241,90,42,.22) !important;
        outline-offset: 2px;
    }

    .micro-divider {
        display: flex;
        align-items: center;
        gap: .8rem;
        margin: 1.2rem 0 .9rem;
        color: var(--fs-faint);
        font-size: .66rem;
        font-weight: 760;
        letter-spacing: .09em;
        text-transform: uppercase;
    }
    .micro-divider::before,
    .micro-divider::after {
        flex: 1;
        height: 1px;
        content: "";
        background: linear-gradient(90deg, transparent, rgba(112,91,77,.16));
    }
    .micro-divider::after { transform: rotate(180deg); }

    div[data-baseweb="input"],
    div[data-baseweb="textarea"] {
        overflow: hidden;
        border: 1px solid rgba(108,84,68,.16);
        border-radius: 14px;
        background: rgba(255,255,255,.88);
        transition: border-color .25s ease, box-shadow .25s ease, transform .25s ease;
    }
    div[data-baseweb="input"]:focus-within,
    div[data-baseweb="textarea"]:focus-within {
        border-color: rgba(241,90,42,.62);
        box-shadow: 0 0 0 4px rgba(241,90,42,.08);
        transform: translateY(-1px);
    }
    textarea, input { color: var(--fs-ink) !important; }
    [data-testid="stWidgetLabel"] p { font-weight: 690; }
    [data-testid="InputInstructions"] { color: var(--fs-faint); }

    .ready-banner,
    .selection-summary,
    .soft-hint,
    .privacy-note {
        display: flex;
        align-items: center;
        gap: .72rem;
        margin-bottom: .65rem;
        padding: .78rem .85rem;
        border-radius: 15px;
        animation: fs-fade-up .45s ease both;
    }
    .ready-banner,
    .selection-summary {
        color: var(--fs-green);
        border: 1px solid rgba(38,133,107,.13);
        background: linear-gradient(120deg, rgba(38,133,107,.08), rgba(255,255,255,.7));
    }
    .ready-icon,
    .summary-icon {
        display: grid;
        flex: 0 0 28px;
        width: 28px;
        height: 28px;
        place-items: center;
        color: #fff;
        border-radius: 9px;
        background: var(--fs-green);
        box-shadow: 0 7px 15px rgba(38,133,107,.18);
    }
    .ready-banner strong,
    .selection-summary strong {
        display: block;
        color: #245f50;
        font-size: .79rem;
    }
    .ready-banner small,
    .selection-summary small {
        display: block;
        margin-top: .1rem;
        color: #64877e;
        font-size: .67rem;
    }
    .soft-hint,
    .privacy-note {
        color: var(--fs-muted);
        border: 1px solid rgba(241,90,42,.09);
        background: rgba(255,247,239,.72);
        font-size: .73rem;
        line-height: 1.45;
    }
    .hint-symbol,
    .privacy-symbol {
        color: var(--fs-coral);
        font-weight: 850;
    }

    [data-testid="stAlert"] {
        border: 1px solid rgba(137,103,54,.12);
        border-radius: 16px;
        box-shadow: 0 9px 24px rgba(82,54,35,.05);
        animation: fs-alert-enter .42s ease both;
    }
    [data-testid="stAlert"] p { line-height: 1.55; }

    [class*="st-key-category-card-"] {
        margin-bottom: .72rem;
        padding: .9rem .95rem .6rem;
        border: 1px solid rgba(103,78,62,.11);
        border-radius: 18px;
        background: linear-gradient(145deg, rgba(255,255,255,.84), rgba(255,249,244,.68));
        box-shadow: 0 8px 22px rgba(78,49,30,.045);
        transition: transform .28s ease, border-color .28s ease, box-shadow .28s ease;
    }
    [class*="st-key-category-card-"]:hover {
        border-color: rgba(241,90,42,.2);
        box-shadow: 0 12px 28px rgba(78,49,30,.075);
        transform: translateY(-2px);
    }

    .category-heading {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: .75rem;
        margin-bottom: .5rem;
    }
    .category-name {
        display: flex;
        align-items: center;
        gap: .55rem;
    }
    .category-spark {
        display: grid;
        width: 27px;
        height: 27px;
        place-items: center;
        color: var(--fs-coral);
        border-radius: 9px;
        background: rgba(241,90,42,.09);
    }
    .category-heading strong { font-size: .88rem; }
    .category-heading small {
        color: var(--fs-faint);
        font-size: .63rem;
        font-weight: 650;
    }

    [data-testid="stCheckbox"] label {
        width: 100%;
        padding: .58rem .62rem;
        border: 1px solid transparent;
        border-radius: 12px;
        transition: color .22s ease, border-color .22s ease, background .22s ease, transform .22s ease;
    }
    [data-testid="stCheckbox"] label:hover {
        border-color: rgba(241,90,42,.15);
        background: rgba(255,247,240,.78);
        transform: translateX(2px);
    }
    [data-testid="stCheckbox"] label:has(input:checked) {
        color: var(--fs-coral-dark);
        border-color: rgba(241,90,42,.18);
        background: linear-gradient(90deg, rgba(241,90,42,.10), rgba(255,255,255,.45));
    }

    .rating-scale {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: .48rem;
        margin: -.2rem 0 1.05rem;
    }
    .scale-segment {
        padding: .62rem .5rem;
        text-align: center;
        border: 1px solid rgba(107,84,68,.09);
        border-radius: 13px;
        background: rgba(255,255,255,.68);
        transition: transform .22s ease, box-shadow .22s ease;
    }
    .scale-segment:hover {
        box-shadow: 0 8px 18px rgba(69,45,30,.07);
        transform: translateY(-2px);
    }
    .scale-segment b {
        display: block;
        font-size: .74rem;
    }
    .scale-segment small {
        display: block;
        margin-top: .12rem;
        color: var(--fs-muted);
        font-size: .58rem;
    }
    .scale-poor b { color: #c84c4c; }
    .scale-average b { color: #c27a24; }
    .scale-good b { color: #4c7f76; }
    .scale-excellent b { color: #23805f; }

    [class*="st-key-rating-row-"] {
        margin-bottom: .7rem;
        padding: .95rem 1rem 1rem;
        border: 1px solid rgba(103,78,62,.11);
        border-radius: 18px;
        background: rgba(255,255,255,.7);
        box-shadow: 0 7px 20px rgba(82,51,31,.04);
        transition: border-color .25s ease, box-shadow .25s ease;
    }
    [class*="st-key-rating-row-"]:hover {
        border-color: rgba(241,90,42,.2);
        box-shadow: 0 10px 24px rgba(82,51,31,.065);
    }
    [data-testid="stSlider"] [role="slider"] {
        border-color: #fff !important;
        background: var(--fs-coral) !important;
        box-shadow: 0 0 0 4px rgba(241,90,42,.12), 0 5px 12px rgba(241,90,42,.24) !important;
        transition: transform .2s ease !important;
    }
    [data-testid="stSlider"] [role="slider"]:hover { transform: scale(1.13); }

    .rating-result-wrap {
        margin-top: -.3rem;
        padding-bottom: .5rem;
    }
    .rating-result {
        display: inline-flex;
        align-items: baseline;
        gap: .2rem;
        padding: .28rem .55rem;
        border-radius: 999px;
        font-size: .65rem;
        font-weight: 750;
        animation: fs-chip-in .3s ease both;
    }
    .rating-result b { font-size: .85rem; }
    .rating-result em {
        margin-left: .18rem;
        font-style: normal;
        letter-spacing: .035em;
        text-transform: uppercase;
    }
    .rating-result.poor { color: #a73b3b; background: rgba(200,76,76,.09); }
    .rating-result.average { color: #a86417; background: rgba(194,122,36,.10); }
    .rating-result.good { color: #3d6e65; background: rgba(76,127,118,.11); }
    .rating-result.excellent { color: #1e7657; background: rgba(35,128,95,.10); }

    [data-testid="stExpander"] {
        overflow: hidden;
        border: 1px solid rgba(103,78,62,.12) !important;
        border-radius: 16px !important;
        background: rgba(255,255,255,.58);
        transition: border-color .25s ease, box-shadow .25s ease;
    }
    [data-testid="stExpander"]:hover {
        border-color: rgba(241,90,42,.2) !important;
        box-shadow: 0 8px 20px rgba(82,52,33,.05);
    }

    [class*="st-key-submit-"] button {
        min-height: 3.2rem !important;
        margin-top: .25rem;
        font-size: .92rem;
        letter-spacing: .01em;
        animation: fs-submit-glow 3s ease-in-out infinite;
    }

    .empty-state {
        display: flex;
        align-items: center;
        gap: .9rem;
        margin-top: 1rem;
        padding: 1rem 1.1rem;
        color: var(--fs-muted);
        border: 1px dashed rgba(241,90,42,.22);
        border-radius: 18px;
        background: rgba(255,255,255,.58);
        animation: fs-fade-up .45s ease both;
    }
    .empty-state-symbol {
        display: grid;
        flex: 0 0 38px;
        width: 38px;
        height: 38px;
        place-items: center;
        color: var(--fs-coral);
        border-radius: 13px;
        background: rgba(241,90,42,.09);
        animation: fs-gentle-float 3s ease-in-out infinite;
    }
    .empty-state strong {
        display: block;
        color: var(--fs-ink);
        font-size: .8rem;
    }
    .empty-state small {
        display: block;
        margin-top: .14rem;
        font-size: .68rem;
        line-height: 1.45;
    }

    .success-visual {
        position: relative;
        display: grid;
        place-items: center;
        min-height: 190px;
        text-align: center;
    }
    .success-rings,
    .success-rings::before,
    .success-rings::after {
        position: absolute;
        width: 120px;
        height: 120px;
        content: "";
        border: 1px solid rgba(38,133,107,.13);
        border-radius: 50%;
        animation: fs-success-ring 2.8s ease-out infinite;
    }
    .success-rings::before { inset: -18px; width: 154px; height: 154px; animation-delay: .5s; }
    .success-rings::after { inset: -36px; width: 190px; height: 190px; animation-delay: 1s; }
    .success-check {
        position: relative;
        z-index: 2;
        display: grid;
        width: 82px;
        height: 82px;
        place-items: center;
        color: #fff;
        font-size: 2.1rem;
        border-radius: 27px;
        background: linear-gradient(145deg, #299b78, #1d725a);
        box-shadow: 0 20px 42px rgba(38,133,107,.26);
        animation: fs-success-pop .7s cubic-bezier(.2,.9,.25,1.25) both;
    }
    .success-kicker {
        position: absolute;
        bottom: .15rem;
        color: var(--fs-green);
        font-size: .67rem;
        font-weight: 820;
        letter-spacing: .14em;
        text-transform: uppercase;
        animation: fs-fade-up .6s .3s ease both;
    }
    .success-message {
        margin: .5rem 0 1.3rem;
        text-align: center;
    }
    .success-message h2 {
        margin: 0;
        font-size: clamp(1.55rem, 5vw, 2.2rem);
    }
    .success-message p {
        max-width: 440px;
        margin: .55rem auto 0;
        color: var(--fs-muted);
        font-size: .86rem;
        line-height: 1.6;
    }

    @keyframes fs-hero-enter {
        from { opacity: 0; transform: translateY(18px) scale(.985); }
        to { opacity: 1; transform: translateY(0) scale(1); }
    }
    @keyframes fs-card-enter {
        from { opacity: 0; transform: translateY(20px); }
        to { opacity: 1; transform: translateY(0); }
    }
    @keyframes fs-fade-up {
        from { opacity: 0; transform: translateY(10px); }
        to { opacity: 1; transform: translateY(0); }
    }
    @keyframes fs-orb-float {
        from { transform: translate3d(-8px, -5px, 0) scale(.96); }
        to { transform: translate3d(18px, 20px, 0) scale(1.08); }
    }
    @keyframes fs-score-float {
        0%, 100% { transform: translateY(0) rotate(-2deg); }
        50% { transform: translateY(-8px) rotate(2deg); }
    }
    @keyframes fs-gentle-float {
        0%, 100% { transform: translateY(0); }
        50% { transform: translateY(-4px); }
    }
    @keyframes fs-star-breathe {
        0%, 100% { box-shadow: 0 8px 22px rgba(242,91,42,.28); transform: scale(1); }
        50% { box-shadow: 0 10px 30px rgba(246,189,69,.42); transform: scale(1.05); }
    }
    @keyframes fs-star-turn { to { transform: rotate(360deg); } }
    @keyframes fs-text-shimmer { to { background-position: -220% center; } }
    @keyframes fs-step-pulse {
        0%, 100% { box-shadow: 0 7px 18px rgba(241,90,42,.25); }
        50% { box-shadow: 0 7px 24px rgba(241,90,42,.42), 0 0 0 6px rgba(241,90,42,.07); }
    }
    @keyframes fs-image-reveal {
        from { opacity: 0; clip-path: inset(10% 0 10% 0 round 20px); transform: scale(.985); }
        to { opacity: 1; clip-path: inset(0 0 0 0 round 20px); transform: scale(1); }
    }
    @keyframes fs-check-pop {
        from { opacity: 0; transform: scale(.4) rotate(-25deg); }
        to { opacity: 1; transform: scale(1) rotate(0); }
    }
    @keyframes fs-alert-enter {
        from { opacity: 0; transform: translateY(-6px); }
        to { opacity: 1; transform: translateY(0); }
    }
    @keyframes fs-chip-in {
        from { opacity: 0; transform: scale(.92); }
        to { opacity: 1; transform: scale(1); }
    }
    @keyframes fs-submit-glow {
        0%, 100% { box-shadow: 0 10px 24px rgba(241,90,42,.21); }
        50% { box-shadow: 0 13px 32px rgba(241,90,42,.34); }
    }
    @keyframes fs-success-pop {
        from { opacity: 0; transform: scale(.35) rotate(-14deg); }
        to { opacity: 1; transform: scale(1) rotate(0); }
    }
    @keyframes fs-success-ring {
        0% { opacity: 0; transform: scale(.58); }
        25% { opacity: .8; }
        100% { opacity: 0; transform: scale(1.35); }
    }

    /* Consistent spacing rhythm for repeated feedback controls. */
    .block-container { padding-bottom: 4rem; }

    [class*="st-key-rating-row-"] {
        margin-bottom: 1rem;
        padding: 1rem 1rem 1.3rem;
    }
    .rating-result-wrap {
        margin-top: -.2rem;
        padding: .15rem 0 .65rem;
    }

    .st-key-feedback-card { padding-bottom: clamp(1.4rem, 4vw, 2.25rem); }
    .st-key-feedback-card .micro-divider { margin: 1.55rem 0 1rem; }
    .st-key-feedback-card [data-testid="stTextArea"] { margin-bottom: .25rem; }
    .st-key-feedback-card [data-testid="stExpander"] {
        margin-top: .35rem;
        margin-bottom: .35rem;
    }
    .st-key-feedback-card .privacy-note {
        margin-top: .5rem;
        margin-bottom: .65rem;
        padding: .9rem 1rem;
    }
    [data-testid="InputInstructions"] { margin-top: .25rem; }

    [class*="st-key-submit-"] {
        padding-top: .55rem;
        padding-bottom: .15rem;
    }
    [class*="st-key-submit-"] button { margin-top: 0; }

    @media (max-width: 700px) {
        .block-container { padding: 1rem .75rem 3rem; }
        .foodstar-hero { min-height: 300px; padding: 1.5rem 1.25rem; border-radius: 25px; }
        .hero-score { display: none; }
        .foodstar-tagline { max-width: 92%; }
        .st-key-menu-card,
        .st-key-selection-card,
        .st-key-feedback-card,
        .st-key-success-card {
            padding: 1.25rem;
            border-radius: 22px;
        }
        .st-key-feedback-card { padding-bottom: 1.4rem; }
        .section-bridge { height: 50px; }
        .section-intro { gap: .8rem; margin-bottom: 1.1rem; }
        div[data-testid="stHorizontalBlock"] { gap: .55rem; }
        .journey-shell { padding: .72rem .55rem; }
        .journey-step { gap: .35rem; }
        .journey-copy small { display: none; }
        .journey-number { flex-basis: 27px; width: 27px; height: 27px; }
        .rating-scale {
            grid-template-columns: repeat(2, 1fr);
            gap: .55rem;
            margin-bottom: 1.15rem;
        }
        [class*="st-key-rating-row-"] {
            margin-bottom: .9rem;
            padding: .95rem .9rem 1.2rem;
        }
        .rating-result-wrap { padding-bottom: .55rem; }
        .st-key-feedback-card .privacy-note {
            align-items: flex-start;
            padding: .85rem .9rem;
        }
        [class*="st-key-submit-"] { padding-top: .5rem; }
        [class*="st-key-submit-"] button { min-height: 3.35rem !important; }
    }

    @media (max-width: 430px) {
        .block-container { padding-right: .65rem; padding-left: .65rem; }
        .foodstar-hero { min-height: 310px; }
        .foodstar-brand { font-size: 3.25rem; }
        .hero-pill { font-size: .68rem; }
        .trust-strip { gap: .6rem 1rem; font-size: .65rem; }
        .journey-copy strong { font-size: .62rem; }
        .journey-line { width: 8px; }
        .st-key-menu-card,
        .st-key-selection-card,
        .st-key-feedback-card,
        .st-key-success-card { padding: 1rem; }
        .st-key-feedback-card { padding-bottom: 1.25rem; }
        .section-intro { gap: .7rem; margin-bottom: 1rem; }
        .section-index { flex-basis: 38px; width: 38px; height: 38px; }
        .upload-note { align-items: flex-start; flex-direction: column; gap: .1rem; }
        [class*="st-key-rating-row-"] {
            padding: .9rem .8rem 1.1rem;
        }
    }

    @media (prefers-reduced-motion: reduce) {
        html { scroll-behavior: auto; }
        *, *::before, *::after {
            animation-duration: .001ms !important;
            animation-iteration-count: 1 !important;
            scroll-behavior: auto !important;
            transition-duration: .001ms !important;
        }
    }
</style>
"""


@st.cache_resource(show_spinner=False)
def _feedback_store() -> FeedbackStore:
    """Create one shared Atlas connection pool per Streamlit process."""

    return initialize_database()


def main() -> None:
    st.set_page_config(
        page_title="FoodStar Feedback",
        page_icon="✦",
        layout="centered",
        initial_sidebar_state="collapsed",
        menu_items={
            "Get Help": "https://github.com/abuawaish/food_star#readme",
            "Report a bug": "https://github.com/abuawaish/food_star/issues/new",
            "About": """
                    ## ✦ FoodStar

                    Mobile-friendly, dish-level restaurant feedback powered by Streamlit, OCR, and MongoDB Atlas.

                    - **Version:** 1.0
                    - **Author:** [abuawaish](https://github.com/abuawaish)
                    - **Source:** [github.com/abuawaish/food_star](https://github.com/abuawaish/food_star)
                    - **License:** [MIT](https://github.com/abuawaish/food_star/blob/main/LICENSE)
                """,
        },
    )
    st.markdown(PAGE_CSS, unsafe_allow_html=True)
    _initialize_session_state()
    _render_header()

    if st.session_state.submission_complete:
        _render_success()
        return

    journey = st.container()
    menu_items = _render_menu_capture()
    if not menu_items:
        with journey:
            _render_journey(1)
        _render_empty_state()
        return

    selected_items, menu_version = _render_item_selection(menu_items)
    with journey:
        _render_journey(3 if selected_items else 2)
    _render_feedback_form(selected_items, menu_version)


def _initialize_session_state() -> None:
    defaults = {
        "menu_text": "",
        "menu_image": None,
        "image_name": "",
        "preview": "",
        "quarter_turns": 0,
        "upload_error": "",
        "ocr_transcript": "",
        "ocr_needs_review": False,
        "submission_complete": False,
        "saved_feedback_id": None,
        "celebrate_success": False,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def _render_header() -> None:
    st.markdown(
        """
        <div class="foodstar-hero">
            <span class="hero-orb hero-orb-one" aria-hidden="true"></span>
            <span class="hero-orb hero-orb-two" aria-hidden="true"></span>
            <div class="foodstar-hero-content">
                <div class="brand-lockup">
                    <div class="brand-mark" aria-hidden="true"><span>✦</span></div>
                    <span class="brand-eyebrow">AI-powered dish feedback</span>
                </div>
                <h1 class="foodstar-brand"><span>Food</span>Star</h1>
                <p class="foodstar-tagline">
                    Your taste matters. Choose the dishes you tried and turn every bite
                    into feedback the restaurant can act on.
                </p>
                <div class="hero-flow" aria-label="How FoodStar works">
                    <span class="hero-pill"><b>01</b> Add menu</span>
                    <span class="hero-pill"><b>02</b> Pick dishes</span>
                    <span class="hero-pill"><b>03</b> Share ratings</span>
                </div>
            </div>
            <div class="hero-score" aria-hidden="true">
                <strong>1–10</strong>
                <small>dish-level rating</small>
            </div>
        </div>
        <div class="trust-strip" aria-label="FoodStar benefits">
            <span class="trust-item"><i class="trust-dot"></i>Anonymous-friendly</span>
            <span class="trust-item"><i class="trust-dot"></i>Images stay in memory</span>
            <span class="trust-item"><i class="trust-dot"></i>Takes about a minute</span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_journey(current_step: int) -> None:
    steps = (
        (1, "Menu", "Upload or enter"),
        (2, "Dishes", "Choose yours"),
        (3, "Rate", "Share feedback"),
    )
    fragments: list[str] = ['<div class="journey-shell" aria-label="Feedback progress">']
    for index, (step, title, subtitle) in enumerate(steps):
        if current_step > step:
            state = "done"
            marker = "✓"
        elif current_step == step:
            state = "active"
            marker = f"{step:02d}"
        else:
            state = ""
            marker = f"{step:02d}"
        fragments.append(
            f"""
            <div class="journey-step {state}">
                <span class="journey-number">{marker}</span>
                <span class="journey-copy"><strong>{title}</strong><small>{subtitle}</small></span>
            </div>
            """
        )
        if index < len(steps) - 1:
            line_state = "done" if current_step > step else ""
            fragments.append(f'<span class="journey-line {line_state}" aria-hidden="true"></span>')
    fragments.append("</div>")
    st.markdown("".join(fragments), unsafe_allow_html=True)


def _render_section_header(step: str, eyebrow: str, title: str, description: str) -> None:
    st.markdown(
        f"""
        <div class="section-intro">
            <span class="section-index">{escape(step)}</span>
            <div class="section-copy">
                <span class="section-eyebrow">{escape(eyebrow)}</span>
                <h2 class="section-title">{escape(title)}</h2>
                <p class="section-description">{escape(description)}</p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _set_menu_text(text: str) -> None:
    st.session_state.menu_text = text
    st.session_state.menu_editor = text


def _save_menu_edit() -> None:
    st.session_state.menu_text = st.session_state.menu_editor
    st.session_state.ocr_needs_review = False


def _change_upload() -> None:
    state = st.session_state
    uploaded = state.get("menu_upload")
    state.update(
        menu_image=None, preview="", quarter_turns=0, image_name="", upload_error=""
    )
    if uploaded is None:
        return
    data = uploaded.getvalue()
    try:
        preview = preview_uri(data)
    except OCRProcessingError as exc:
        state.upload_error = str(exc)
    else:
        _clear_dynamic_state()
        _set_menu_text("")
        state.ocr_transcript = ""
        state.ocr_needs_review = False
        state.preview = preview
        state.menu_image = data
        state.image_name = uploaded.name


def _rotate_menu() -> None:
    state = st.session_state
    turns = (state.quarter_turns + 1) % 4
    state.preview = preview_uri(state.menu_image, turns)
    state.quarter_turns = turns


def _render_menu_capture() -> tuple[MenuItem, ...]:
    with st.container(key="menu-card"):
        _render_section_header(
            "01",
            "Menu magic",
            "Add the restaurant menu",
            "Upload a clear menu image, then review the dishes before rating.",
        )
        st.markdown(
            """
            <div class="upload-note">
                <span>DRAG, DROP OR BROWSE</span>
                <span>JPG · PNG · WEBP · MAX 10 MB</span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        uploaded_file = st.file_uploader(
            "Menu image",
            type=("jpg", "jpeg", "png", "webp"),
            label_visibility="collapsed",
            key="menu_upload",
            on_change=_change_upload,
        )
        if st.session_state.upload_error:
            st.error(st.session_state.upload_error)

        if st.session_state.menu_image is not None:
            safe_filename = escape(st.session_state.image_name or "Uploaded menu")
            st.markdown(
                f"""
                <div class="image-ready">
                    <span class="image-ready-check">✓</span>
                    <span>Image ready</span>
                    <span class="image-ready-name">{safe_filename}</span>
                </div>
                """,
                unsafe_allow_html=True,
            )
            st.image(st.session_state.preview, caption="Uploaded menu", width="stretch")
            st.button("Rotate 90° clockwise", on_click=_rotate_menu)
            if uploaded_file is None:
                # The uploader is recreated after the confirmation screen.
                st.button("Remove saved image", on_click=_change_upload)

            process_column, sample_column = st.columns(2)
            with process_column:
                process_menu = st.button(
                    "Extract menu items",
                    type="primary",
                    width="stretch",
                )
            with sample_column:
                load_sample = st.button("Load sample", width="stretch")

            if process_menu:
                with st.spinner("Reading the menu image..."):
                    try:
                        extraction = extract_menu(
                            st.session_state.menu_image, st.session_state.quarter_turns
                        )
                    except OCRUnavailableError as exc:
                        st.warning(str(exc))
                    except OCRProcessingError as exc:
                        st.error(str(exc))
                    else:
                        _set_menu_text(extraction.menu_text)
                        st.session_state.ocr_transcript = extraction.raw_text
                        st.session_state.ocr_needs_review = extraction.needs_review
                        st.rerun()
            if load_sample:
                _load_sample_menu()
        elif st.button("Try the sample menu", width="stretch"):
            _load_sample_menu()

        st.markdown(
            '<div class="micro-divider">Review and refine</div>', unsafe_allow_html=True
        )
        if st.session_state.ocr_needs_review:
            st.warning(
                "Some text was hard to read. Check against the preview or upload a closer crop of one menu column."
            )
        if st.session_state.ocr_transcript:
            with st.expander("View full OCR text"):
                st.text(st.session_state.ocr_transcript)
        if "menu_editor" not in st.session_state:
            st.session_state.menu_editor = st.session_state.menu_text
        st.text_area(
            "Detected menu text",
            key="menu_editor",
            on_change=_save_menu_edit,
            height=180,
            placeholder="Starters\nChicken Wings\nVeg Spring Roll\n\nMain Course\nButter Chicken",
            help="Put category headings and food items on separate lines. Remove any OCR mistakes.",
        )

        menu_items = parse_menu_text(st.session_state.menu_text)
        if st.session_state.menu_text:
            if menu_items and st.session_state.ocr_needs_review:
                st.caption(f"{len(menu_items)} possible dishes. Edit any incorrect entries above.")
            elif menu_items:
                item_word = "dish" if len(menu_items) == 1 else "dishes"
                st.markdown(
                    f"""
                    <div class="ready-banner">
                        <span class="ready-icon">✓</span>
                        <span><strong>{len(menu_items)} {item_word} ready</strong>
                        <small>Review the names and categories before choosing your dishes.</small></span>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
            else:
                st.warning(
                    "No food items were recognized. Put each item on its own line and try again."
                )
        return menu_items


def _load_sample_menu() -> None:
    _clear_dynamic_state()
    _set_menu_text(SAMPLE_MENU)
    st.session_state.ocr_transcript = ""
    st.session_state.ocr_needs_review = False
    st.rerun()


def _render_empty_state() -> None:
    st.markdown(
        """
        <div class="empty-state">
            <span class="empty-state-symbol" aria-hidden="true">✦</span>
            <span><strong>Your dish journey starts above</strong>
            <small>Upload a menu, try the sample, or type dishes manually to continue.</small></span>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_item_selection(
    menu_items: tuple[MenuItem, ...],
) -> tuple[list[MenuItem], str]:
    st.markdown('<div class="section-bridge"><span></span></div>', unsafe_allow_html=True)
    menu_version = _menu_version(menu_items)
    grouped_items: dict[str, list[MenuItem]] = defaultdict(list)
    for item in menu_items:
        grouped_items[item.category].append(item)

    selected_items: list[MenuItem] = []
    item_number = 0
    with st.container(key="selection-card"):
        _render_section_header(
            "02",
            "Your table",
            "Which dishes did you have?",
            "Choose only the items you ordered and consumed. You can select more than one.",
        )

        for group_number, (category, category_items) in enumerate(grouped_items.items()):
            with st.container(key=f"category-card-{group_number}"):
                item_word = "item" if len(category_items) == 1 else "items"
                st.markdown(
                    f"""
                    <div class="category-heading">
                        <span class="category-name"><i class="category-spark">✦</i>
                        <strong>{escape(category)}</strong></span>
                        <small>{len(category_items)} {item_word}</small>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                for item in category_items:
                    key = f"consumed_{menu_version}_{item_number}"
                    if st.checkbox(item.name, key=key):
                        selected_items.append(item)
                    item_number += 1

        if selected_items:
            selected_word = "dish" if len(selected_items) == 1 else "dishes"
            st.markdown(
                f"""
                <div class="selection-summary">
                    <span class="summary-icon">✓</span>
                    <span><strong>{len(selected_items)} {selected_word} selected</strong>
                    <small>Your personal rating controls are ready below.</small></span>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                """
                <div class="soft-hint"><span class="hint-symbol">＋</span>
                Select at least one consumed dish to unlock its rating control.</div>
                """,
                unsafe_allow_html=True,
            )
    return selected_items, menu_version


def _render_feedback_form(
    selected_items: list[MenuItem],
    menu_version: str,
) -> None:
    st.markdown('<div class="section-bridge"><span></span></div>', unsafe_allow_html=True)
    with st.container(key="feedback-card"):
        _render_section_header(
            "03",
            "Taste report",
            "Rate your experience",
            "Give each selected dish a score from 1 to 10, then add anything else we should know.",
        )
        st.markdown(
            """
            <div class="rating-scale" aria-label="Rating guide">
                <span class="scale-segment scale-poor"><b>1–3</b><small>Poor</small></span>
                <span class="scale-segment scale-average"><b>4–6</b><small>Average</small></span>
                <span class="scale-segment scale-good"><b>7–8</b><small>Good</small></span>
                <span class="scale-segment scale-excellent"><b>9–10</b><small>Excellent</small></span>
            </div>
            """,
            unsafe_allow_html=True,
        )

        ratings: dict[MenuItem, int] = {}
        if not selected_items:
            st.info("Select at least one consumed item above before submitting feedback.")
        else:
            for item in selected_items:
                token = _item_token(item)
                with st.container(key=f"rating-row-{menu_version}-{token}"):
                    rating = st.select_slider(
                        f"{item.name} rating",
                        options=list(range(1, 11)),
                        value=8,
                        key=f"rating_{menu_version}_{token}",
                    )
                    numeric_rating = int(rating)
                    ratings[item] = numeric_rating
                    label = rating_label(numeric_rating)
                    st.markdown(
                        f"""
                        <div class="rating-result-wrap">
                            <span class="rating-result {label.casefold()}">
                                <b>{numeric_rating}</b><span>/10</span><em>{label}</em>
                            </span>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

        st.markdown('<div class="micro-divider">A little more context</div>', unsafe_allow_html=True)
        comment = st.text_area(
            "Comments",
            key=f"comment_{menu_version}",
            max_chars=1000,
            height=130,
            placeholder="What delighted you? What could make the dish even better?",
        )

        with st.expander("Customer information (optional)"):
            st.caption("Leave every field blank to submit anonymously.")
            name = st.text_input(
                "Name",
                key=f"name_{menu_version}",
                max_chars=100,
                autocomplete="name",
            )
            email = st.text_input(
                "Email",
                key=f"email_{menu_version}",
                max_chars=254,
                autocomplete="email",
            )
            mobile = st.text_input(
                "Mobile number",
                key=f"mobile_{menu_version}",
                max_chars=30,
                autocomplete="tel",
            )

        st.markdown(
            """
            <div class="privacy-note"><span class="privacy-symbol">◇</span>
            Personal details are optional and stored only with this feedback submission.</div>
            """,
            unsafe_allow_html=True,
        )
        submitted = st.button(
            "Submit feedback",
            key=f"submit_{menu_version}",
            disabled=not selected_items,
            type="primary",
            width="stretch",
        )

    if not submitted:
        return

    customer = CustomerInfo(name=name, email=email, mobile=mobile)
    try:
        normalized_comment, normalized_customer = validate_feedback(
            selected_items,
            ratings,
            comment,
            customer,
        )
        feedback_id = _feedback_store().save_feedback(
            selected_items,
            ratings,
            normalized_comment,
            normalized_customer,
        )
    except FeedbackValidationError as exc:
        st.error(str(exc))
    except PersistenceConfigurationError:
        LOGGER.error("FoodStar feedback storage is not configured")
        st.error(
            "Feedback storage needs configuration. Your draft is still here. Please contact the restaurant."
        )
    except PersistenceError:
        LOGGER.exception("FoodStar feedback persistence failed")
        st.error(
            "Your feedback could not be saved. Please wait a moment and try again."
        )
    except ValueError:
        st.error(
            "Your feedback could not be saved. Please wait a moment and try again."
        )
    else:
        st.session_state.saved_feedback_id = feedback_id
        st.session_state.submission_complete = True
        st.session_state.celebrate_success = True
        st.rerun()


def _render_success() -> None:
    if st.session_state.celebrate_success:
        st.balloons()
        st.session_state.celebrate_success = False

    with st.container(key="success-card"):
        st.markdown(
            """
            <div class="success-visual">
                <span class="success-rings" aria-hidden="true"></span>
                <span class="success-check">✓</span>
                <span class="success-kicker">Feedback delivered</span>
            </div>
            <div class="success-message">
                <h2>You made every bite count.</h2>
                <p>Your item-level ratings give the restaurant a clear, useful path to an even
                better dining experience.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.success(
            "Thank you for your feedback!\n\n"
            "Your ratings have been recorded successfully."
        )
        if st.button("Submit another response", type="primary", width='stretch'):
            _clear_dynamic_state()
            st.session_state.submission_complete = False
            st.session_state.saved_feedback_id = None
            st.rerun()


def _clear_dynamic_state() -> None:
    prefixes = (
        "consumed_",
        "rating_",
        "comment_",
        "name_",
        "email_",
        "mobile_",
        "submit_",
    )
    for key in list(st.session_state):
        if key.startswith(prefixes):
            del st.session_state[key]
    st.session_state.submission_complete = False
    st.session_state.saved_feedback_id = None
    st.session_state.celebrate_success = False


def _menu_version(menu_items: tuple[MenuItem, ...]) -> str:
    menu_signature = "\n".join(f"{item.category}\0{item.name}" for item in menu_items)
    return hashlib.sha256(menu_signature.encode("utf-8")).hexdigest()[:12]


def _item_token(item: MenuItem) -> str:
    signature = f"{item.category}\0{item.name}"
    return hashlib.sha256(signature.encode("utf-8")).hexdigest()[:8]


if __name__ == "__main__":
    main()
