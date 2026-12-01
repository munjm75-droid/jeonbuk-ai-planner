from datetime import datetime, timedelta
import html
from io import BytesIO
import logging
import os
import re
from typing import List
from urllib.parse import quote, unquote

from google import genai
from google.genai import types
from gtts import gTTS
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import Runnable
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel, Field
import requests
import streamlit as st

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------
# 0. 페이지 기본 설정 & 시안 동일 에디토리얼 CSS 주입
# ---------------------------------------------------------
st.set_page_config(
    page_title="전북특별자치도 실시간 로컬 여행 플래너",
    page_icon="🗺️",
    layout="wide",
    initial_sidebar_state="expanded",
)


def inject_editorial_css():
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Gowun+Batang:wght@400;700&family=Gowun+Dodum&family=Noto+Sans+KR:wght@400;500;600;700&display=swap');

        :root {
            --cream: #F3EDE2;
            --warm-card: #FFFFFF;
            --warm-sand: #F7F2E9;
            --warm-border: rgba(168, 134, 96, 0.35);
            --forest: #1B4332;
            --forest-light: #2D6A4F;
            --forest-soft: #E6F4EE;
            --coral: #E05A47;
            --coral-hover: #C84B39;
            --coral-soft: #FDF0EE;
            --transit-bg: #EFF6FF;
            --transit-border: rgba(37, 99, 235, 0.28);
            --transit-ink: #1E40AF;
            --ink: #292524;
            --ink-muted: #57534E;
        }

        /* 전체 배경을 한 톤 차분한 샌드 크림으로 설정해 순백색 카드와 뚜렷하게 대비 */
        html, body, [data-testid="stAppViewContainer"], [data-testid="stMain"], .main {
            background-color: var(--cream) !important;
            color: var(--ink) !important;
            font-family: 'Gowun Dodum', 'Noto Sans KR', sans-serif !important;
            word-break: keep-all !important;
        }

        [data-testid="stHeader"] {
            background-color: rgba(243, 237, 226, 0.88) !important;
            backdrop-filter: blur(8px);
        }
        .block-container {
            padding-top: 2rem !important;
            padding-bottom: 4rem !important;
            max-width: 1320px !important;
        }

        /* 사이드바 카드형 디자인 */
        [data-testid="stSidebar"] {
            background-color: var(--cream) !important;
            border-right: 1px solid rgba(168, 134, 96, 0.22) !important;
            min-width: 320px !important;
        }
        [data-testid="stSidebar"] > div:first-child {
            background-color: var(--warm-card) !important;
            margin: 1rem 0.65rem 1rem 0.85rem;
            padding: 1.4rem 1.15rem !important;
            border-radius: 24px;
            border: 1.5px solid var(--warm-border);
            box-shadow: 0 12px 28px -8px rgba(120, 95, 65, 0.14);
        }

        [data-testid="stSidebar"] label {
            font-size: 0.82rem !important;
            font-weight: 600 !important;
            color: var(--ink-muted) !important;
            word-break: keep-all !important;
        }
        [data-testid="stSidebar"] [data-baseweb="select"] > div,
        [data-testid="stSidebar"] [data-baseweb="input"] > div {
            background-color: #FAF7F2 !important;
            border-radius: 12px !important;
            border-color: rgba(168, 134, 96, 0.32) !important;
            font-size: 0.88rem !important;
        }

        /* 1. 사이드바 여행 일정 세그먼트 버튼: 3열 균등 배치 + 활성 버튼 포레스트 그린(#1B4332) 강제 적용 */
        [data-testid="stSidebar"] [data-baseweb="button-group"],
        [data-testid="stSidebar"] [data-testid="stSegmentedControl"] > div {
            display: grid !important;
            grid-template-columns: repeat(3, 1fr) !important;
            gap: 5px !important;
            width: 100% !important;
        }
        [data-testid="stSidebar"] [data-baseweb="button-group"] button,
        [data-testid="stSidebar"] [data-testid="stSegmentedControl"] button {
            width: 100% !important;
            min-width: 0 !important;
            padding: 0.48rem 0.15rem !important;
            border-radius: 10px !important;
            font-size: 0.76rem !important;
            white-space: nowrap !important;
            overflow: visible !important;
            text-overflow: clip !important;
            background-color: #FAF7F2 !important;
            border: 1px solid rgba(168, 134, 96, 0.35) !important;
            color: var(--ink-muted) !important;
            font-weight: 600 !important;
        }
        [data-testid="stSidebar"] [data-baseweb="button-group"] button[aria-pressed="true"],
        [data-testid="stSidebar"] [data-baseweb="button-group"] button[aria-checked="true"],
        [data-testid="stSidebar"] [data-testid="stSegmentedControl"] button[aria-pressed="true"],
        [data-testid="stSidebar"] [data-testid="stSegmentedControl"] button[aria-checked="true"],
        [data-testid="stSidebar"] button[kind="segmented_controlActive"],
        [data-testid="stSidebar"] button[data-testid="stBaseButton-segmented_controlActive"] {
            background-color: #1B4332 !important;
            border: 1px solid #1B4332 !important;
            color: #FFFFFF !important;
            font-weight: 700 !important;
            box-shadow: 0 3px 8px rgba(27, 67, 50, 0.25) !important;
        }
        [data-testid="stSidebar"] [data-baseweb="button-group"] button[aria-pressed="true"] p,
        [data-testid="stSidebar"] [data-baseweb="button-group"] button[aria-pressed="true"] span,
        [data-testid="stSidebar"] [data-testid="stSegmentedControl"] button[aria-pressed="true"] p,
        [data-testid="stSidebar"] [data-testid="stSegmentedControl"] button[aria-checked="true"] p,
        [data-testid="stSidebar"] button[kind="segmented_controlActive"] p,
        [data-testid="stSidebar"] button[data-testid="stBaseButton-segmented_controlActive"] p {
            color: #FFFFFF !important;
            font-weight: 700 !important;
        }

        /* Primary CTA 버튼 (사이드바 및 본문 공통, [data-testid="stMain"] 포함) */
        [data-testid="stSidebar"] button[kind="primary"],
        [data-testid="stSidebar"] button[data-testid="stBaseButton-primary"],
        [data-testid="stMain"] button[kind="primary"],
        [data-testid="stMain"] button[data-testid="stBaseButton-primary"],
        .main button[kind="primary"],
        .main button[data-testid="stBaseButton-primary"] {
            background: linear-gradient(90deg, #E05A47 0%, #EE7752 100%) !important;
            color: #FFFFFF !important;
            border: none !important;
            border-radius: 14px !important;
            padding: 0.74rem 0.5rem !important;
            font-weight: 700 !important;
            font-size: 0.82rem !important;
            white-space: nowrap !important;
            box-shadow: 0 8px 20px -4px rgba(224, 90, 71, 0.4) !important;
        }
        [data-testid="stSidebar"] button[kind="primary"] p,
        [data-testid="stSidebar"] button[data-testid="stBaseButton-primary"] p,
        [data-testid="stMain"] button[kind="primary"] p,
        [data-testid="stMain"] button[data-testid="stBaseButton-primary"] p,
        .main button[kind="primary"] p {
            color: #FFFFFF !important;
            font-weight: 700 !important;
        }

        /* 메인 영역 일반 보조 버튼 (시군 칩 · 추천 코스 · 홈 복귀, [data-testid="stMain"] 포함) */
        [data-testid="stMain"] button[kind="secondary"],
        [data-testid="stMain"] button[data-testid="stBaseButton-secondary"],
        .main button[kind="secondary"],
        .main button[data-testid="stBaseButton-secondary"] {
            background-color: #FFFFFF !important;
            border: 1.5px solid rgba(224, 90, 71, 0.38) !important;
            color: var(--coral) !important;
            border-radius: 12px !important;
            padding: 0.5rem 0.75rem !important;
            font-size: 0.82rem !important;
            font-weight: 700 !important;
            white-space: nowrap !important;
            transition: all 0.2s ease !important;
            box-shadow: 0 3px 10px rgba(120, 95, 65, 0.08) !important;
        }
        [data-testid="stMain"] button[kind="secondary"] p,
        [data-testid="stMain"] button[data-testid="stBaseButton-secondary"] p,
        .main button[kind="secondary"] p,
        .main button[data-testid="stBaseButton-secondary"] p {
            color: var(--coral) !important;
            font-weight: 700 !important;
        }
        [data-testid="stMain"] button[kind="secondary"]:hover,
        [data-testid="stMain"] button[data-testid="stBaseButton-secondary"]:hover,
        .main button[kind="secondary"]:hover,
        .main button[data-testid="stBaseButton-secondary"]:hover {
            background-color: var(--coral) !important;
            color: #FFFFFF !important;
            border-color: var(--coral) !important;
            transform: translateY(-1px) !important;
            box-shadow: 0 6px 14px rgba(224, 90, 71, 0.22) !important;
        }
        [data-testid="stMain"] button[kind="secondary"]:hover p,
        [data-testid="stMain"] button[data-testid="stBaseButton-secondary"]:hover p,
        .main button[kind="secondary"]:hover p,
        .main button[data-testid="stBaseButton-secondary"]:hover p {
            color: #FFFFFF !important;
        }

        /* Expander (축제 조회 배너) */
        [data-testid="stExpander"] {
            background-color: #FFFDF7 !important;
            border: 1.5px solid rgba(217, 119, 6, 0.32) !important;
            border-radius: 18px !important;
            box-shadow: 0 6px 18px -6px rgba(180, 130, 50, 0.12) !important;
        }
        [data-testid="stExpander"] summary {
            color: #78350F !important;
            font-weight: 600 !important;
            font-size: 0.92rem !important;
        }

        /* 커스텀 에디토리얼 컴포넌트 */
        .api-pill {
            display: flex;
            align-items: center;
            gap: 8px;
            background-color: var(--forest-soft);
            border: 1px solid rgba(27, 67, 50, 0.2);
            color: var(--forest);
            padding: 9px 12px;
            border-radius: 14px;
            font-size: 0.74rem;
            font-weight: 600;
            white-space: nowrap;
            margin-bottom: 0.85rem;
        }
        .pulse-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            background-color: #059669;
            box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.25);
            flex-shrink: 0;
        }

        /* 상태 분리 안내 배너 */
        .committed-status-bar {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
            background: var(--forest-soft);
            border: 1px solid rgba(27, 67, 50, 0.24);
            border-radius: 14px;
            padding: 0.65rem 1rem;
            margin-bottom: 0.85rem;
            font-size: 0.84rem;
            color: var(--forest);
        }
        .draft-diff-banner {
            background: #FFFBEB;
            border: 1.5px solid rgba(217, 119, 6, 0.45);
            border-left: 5px solid #D97706;
            border-radius: 14px;
            padding: 0.85rem 1.1rem;
            margin-bottom: 0.65rem;
            font-size: 0.86rem;
            color: #78350F;
            line-height: 1.55;
        }

        /* 따뜻한 감성 히어로 헤더 */
        .hero-card {
            background: linear-gradient(135deg, #FFFFFF 0%, #FAF5EC 100%);
            border: 1.5px solid rgba(168, 134, 96, 0.38);
            border-left: 6px solid var(--forest);
            border-radius: 24px;
            padding: 1.85rem 2.2rem;
            box-shadow: 0 14px 32px -8px rgba(120, 95, 65, 0.15), 0 4px 10px -2px rgba(27, 67, 50, 0.05);
            margin-bottom: 1.35rem;
        }
        .hero-badge {
            display: inline-flex;
            align-items: center;
            gap: 8px;
            background: rgba(27, 67, 50, 0.08);
            border: 1px solid rgba(27, 67, 50, 0.15);
            color: var(--forest);
            padding: 4px 14px;
            border-radius: 999px;
            font-family: 'Noto Sans KR', sans-serif;
            font-size: 0.72rem;
            font-weight: 700;
            letter-spacing: 0.05em;
            margin-bottom: 0.8rem;
        }
        .hero-title {
            font-family: 'Gowun Batang', serif !important;
            font-size: clamp(1.38rem, 2.3vw, 1.88rem);
            font-weight: 700;
            color: var(--forest);
            margin: 0;
            letter-spacing: -0.02em;
            line-height: 1.38;
            word-break: keep-all;
        }
        .hero-sub {
            font-family: 'Gowun Dodum', sans-serif !important;
            margin-top: 0.6rem;
            font-size: 0.96rem;
            color: var(--ink-muted);
            line-height: 1.65;
            word-break: keep-all;
        }

        /* 랜딩 페이지 전용 카드 스타일 */
        .landing-grid {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 1.15rem;
            margin-bottom: 1.4rem;
        }
        @media (max-width: 900px) {
            .landing-grid { grid-template-columns: 1fr; }
        }
        .landing-feature-card {
            background: var(--warm-card);
            border: 1.5px solid var(--warm-border);
            border-radius: 20px;
            padding: 1.45rem 1.35rem;
            box-shadow: 0 8px 22px -6px rgba(120, 95, 65, 0.12);
        }
        .landing-icon-box {
            display: inline-flex;
            align-items: center;
            justify-content: center;
            width: 42px;
            height: 42px;
            border-radius: 12px;
            background: var(--forest-soft);
            font-size: 1.35rem;
            margin-bottom: 0.75rem;
        }
        .landing-card-title {
            font-family: 'Gowun Batang', serif !important;
            font-size: 0.98rem !important;
            font-weight: 700 !important;
            line-height: 1.35 !important;
            letter-spacing: -0.02em !important;
            word-break: keep-all !important;
            color: var(--forest) !important;
            margin: 0 0 0.45rem 0 !important;
        }
        .landing-card-desc, .spot-desc, .timeline-desc {
            word-break: keep-all !important;
            text-wrap: pretty !important;
        }
        .landing-card-desc {
            font-size: 0.87rem;
            color: var(--ink-muted);
            line-height: 1.6;
            margin: 0;
        }
        .landing-guide-banner {
            background: linear-gradient(135deg, #1B4332 0%, #245540 100%);
            border-radius: 20px;
            padding: 1.45rem 1.8rem;
            color: #FFFFFF;
            margin-bottom: 0.85rem;
            box-shadow: 0 12px 28px -8px rgba(27, 67, 50, 0.25);
        }

        .section-header-row {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 10px;
            margin: 1.4rem 0 0.85rem 0;
        }
        .section-main-title {
            font-family: 'Gowun Batang', serif !important;
            font-size: 1.42rem;
            font-weight: 700;
            color: var(--forest);
            margin: 0;
            word-break: keep-all;
        }
        .meta-pill {
            background: var(--warm-card);
            border: 1px solid var(--warm-border);
            color: var(--forest);
            padding: 5px 14px;
            border-radius: 999px;
            font-size: 0.8rem;
            font-weight: 600;
            white-space: nowrap;
            box-shadow: 0 2px 8px rgba(120, 95, 65, 0.08);
        }
        .concept-quote-card {
            background: linear-gradient(135deg, #1B4332 0%, #245540 100%);
            border: 1.5px solid rgba(255, 255, 255, 0.15);
            border-radius: 22px;
            padding: 1.65rem 2rem;
            color: #FFFFFF;
            box-shadow: 0 12px 30px -8px rgba(27, 67, 50, 0.28);
            margin-bottom: 1.2rem;
        }
        .concept-label {
            display: block;
            font-size: 0.78rem;
            font-weight: 700;
            letter-spacing: 0.04em;
            color: #A7F3D0;
            margin-bottom: 0.45rem;
        }
        .concept-quote {
            font-family: 'Gowun Batang', serif !important;
            font-size: 1.18rem;
            font-weight: 700;
            line-height: 1.65;
            margin: 0;
            color: #FFFFFF;
            word-break: keep-all;
        }

        /* 상단 오디오 가이드 배너 */
        .audio-banner-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            flex-wrap: wrap;
            gap: 8px;
            background: var(--coral-soft);
            border: 1.5px solid rgba(224, 90, 71, 0.32);
            border-radius: 16px;
            padding: 0.8rem 1.2rem;
            margin-bottom: 0.5rem;
            box-shadow: 0 6px 18px -6px rgba(224, 90, 71, 0.14);
        }

        /* 예외 발생 시 원문 데이터 안내 카드 */
        .fallback-raw-card {
            background: var(--warm-card);
            border: 1.5px solid rgba(168, 134, 96, 0.35);
            border-radius: 22px;
            padding: 1.6rem 1.8rem;
            margin-top: 1rem;
            box-shadow: 0 8px 22px -6px rgba(120, 95, 65, 0.12);
        }
        .raw-spot-row {
            padding: 0.65rem 0.9rem;
            background: #FAF7F2;
            border: 1px solid rgba(168, 134, 96, 0.22);
            border-radius: 12px;
            margin-bottom: 0.5rem;
            font-size: 0.9rem;
            color: var(--ink);
        }

        /* 클릭 가능한 3열 포토 카드 그리드 */
        .spot-grid {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 1.2rem;
            margin-bottom: 1.85rem;
        }
        @media (max-width: 900px) {
            .spot-grid { grid-template-columns: 1fr; }
        }
        a.spot-card-link {
            display: block;
            text-decoration: none !important;
            color: inherit !important;
            background: var(--warm-card);
            border: 1.5px solid var(--warm-border);
            border-radius: 20px;
            overflow: hidden;
            box-shadow: 0 10px 24px -6px rgba(120, 95, 65, 0.14);
            transition: transform 0.25s ease, box-shadow 0.25s ease, border-color 0.25s ease;
        }
        a.spot-card-link:hover {
            transform: translateY(-5px);
            border-color: var(--coral);
            box-shadow: 0 16px 32px -8px rgba(224, 90, 71, 0.24);
        }
        .spot-img-wrap {
            position: relative;
            width: 100%;
            aspect-ratio: 4 / 3;
            background: #EAE3D5;
            overflow: hidden;
        }
        .spot-img-wrap img {
            width: 100%;
            height: 100%;
            object-fit: cover;
            transition: transform 0.4s ease;
        }
        a.spot-card-link:hover .spot-img-wrap img {
            transform: scale(1.05);
        }
        .spot-badge {
            position: absolute;
            top: 12px;
            left: 12px;
            background: rgba(255, 255, 255, 0.95);
            border: 1px solid rgba(168, 134, 96, 0.25);
            color: var(--forest);
            padding: 4px 12px;
            border-radius: 999px;
            font-size: 0.74rem;
            font-weight: 700;
        }
        .spot-badge.coral {
            color: var(--coral);
        }
        .spot-link-pill {
            position: absolute;
            bottom: 10px;
            right: 10px;
            background: rgba(27, 67, 50, 0.9);
            backdrop-filter: blur(4px);
            color: #FFFFFF;
            padding: 4px 11px;
            border-radius: 999px;
            font-size: 0.71rem;
            font-weight: 600;
            transition: background-color 0.2s ease;
        }
        a.spot-card-link:hover .spot-link-pill {
            background: var(--coral);
        }
        .spot-body {
            padding: 1rem 1.15rem 1.2rem 1.15rem;
        }
        .spot-title {
            font-family: 'Gowun Batang', serif !important;
            font-size: 1.04rem;
            font-weight: 700;
            color: var(--ink);
            margin: 0 0 0.3rem 0;
            word-break: keep-all;
        }
        .spot-desc {
            font-size: 0.84rem;
            color: var(--ink-muted);
            margin: 0;
            line-height: 1.5;
        }

        .festival-note-box {
            background: #FFFDF7;
            border: 1px solid rgba(168, 134, 96, 0.3);
            border-radius: 14px;
            padding: 0.85rem 1.1rem;
            font-size: 0.86rem;
            color: var(--ink-muted);
            line-height: 1.6;
            margin: 0.75rem 0 1.2rem 0;
        }
        .day-header {
            display: flex;
            align-items: center;
            gap: 10px;
            margin: 1.5rem 0 0.9rem 0;
        }
        .day-pill {
            background: var(--forest);
            color: #FFFFFF;
            font-size: 0.78rem;
            font-weight: 700;
            padding: 5px 13px;
            border-radius: 10px;
            white-space: nowrap;
        }
        .day-title {
            font-family: 'Gowun Batang', serif !important;
            font-size: 1.16rem;
            font-weight: 700;
            color: var(--ink);
            margin: 0;
            word-break: keep-all;
        }

        /* 2. 타임라인 카드: stLayoutWrapper 포함 매칭 -> 순백색 카드 + 왼쪽 5px 코랄 강조선 */
        [data-testid="stMain"] div[data-testid="stVerticalBlock"]:has(> [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"] .timeline-card-marker),
        [data-testid="stMain"] div[data-testid="stVerticalBlock"]:has(> [data-testid="stHorizontalBlock"] .timeline-card-marker) {
            background-color: #FFFFFF !important;
            border: 1.5px solid rgba(168, 134, 96, 0.35) !important;
            border-left: 5px solid #E05A47 !important;
            border-radius: 18px !important;
            padding: 1.15rem 1.35rem !important;
            box-shadow: 0 8px 22px -6px rgba(120, 95, 65, 0.14) !important;
            margin-bottom: 0.95rem !important;
        }

        /* 3. 카드 내부 '▶ 현장 음성 듣기' 버튼 -> 연코랄 배경 + 둥근 알약 스타일 */
        [data-testid="stMain"] div[data-testid="stVerticalBlock"]:has(> [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"] .timeline-card-marker) button,
        [data-testid="stMain"] div[data-testid="stVerticalBlock"]:has(> [data-testid="stHorizontalBlock"] .timeline-card-marker) button {
            background-color: #FDF0EE !important;
            border: 1.5px solid rgba(224, 90, 71, 0.45) !important;
            color: #E05A47 !important;
            border-radius: 999px !important;
            padding: 0.42rem 1rem !important;
            font-size: 0.82rem !important;
            font-weight: 700 !important;
            box-shadow: 0 2px 6px rgba(224, 90, 71, 0.12) !important;
        }
        [data-testid="stMain"] div[data-testid="stVerticalBlock"]:has(> [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"] .timeline-card-marker) button p,
        [data-testid="stMain"] div[data-testid="stVerticalBlock"]:has(> [data-testid="stHorizontalBlock"] .timeline-card-marker) button p {
            color: #E05A47 !important;
            font-weight: 700 !important;
        }
        [data-testid="stMain"] div[data-testid="stVerticalBlock"]:has(> [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"] .timeline-card-marker) button:hover,
        [data-testid="stMain"] div[data-testid="stVerticalBlock"]:has(> [data-testid="stHorizontalBlock"] .timeline-card-marker) button:hover {
            background-color: #E05A47 !important;
            border-color: #E05A47 !important;
            color: #FFFFFF !important;
        }
        [data-testid="stMain"] div[data-testid="stVerticalBlock"]:has(> [data-testid="stLayoutWrapper"] > [data-testid="stHorizontalBlock"] .timeline-card-marker) button:hover p,
        [data-testid="stMain"] div[data-testid="stVerticalBlock"]:has(> [data-testid="stHorizontalBlock"] .timeline-card-marker) button:hover p {
            color: #FFFFFF !important;
        }

        .timeline-top {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
            margin-bottom: 0.45rem;
        }
        .time-badge {
            background: var(--forest-soft);
            color: var(--forest);
            font-size: 0.8rem;
            font-weight: 700;
            padding: 4px 11px;
            border-radius: 8px;
            white-space: nowrap;
        }
        .place-name {
            font-family: 'Gowun Batang', serif !important;
            font-size: 1.12rem;
            font-weight: 700;
            color: var(--ink);
            word-break: keep-all;
        }
        .docent-tag {
            background: var(--coral-soft);
            border: 1px solid rgba(224, 90, 71, 0.32);
            color: var(--coral);
            font-size: 0.76rem;
            font-weight: 700;
            padding: 3px 11px;
            border-radius: 999px;
            white-space: nowrap;
        }
        .timeline-desc {
            font-size: 0.91rem;
            color: var(--ink-muted);
            line-height: 1.68;
            margin: 0;
        }
        /* 국토교통부 TAGO 실시간 대중교통 정류장·노선 박스 */
        .tago-transit-box {
            margin-top: 0.65rem;
            background: var(--transit-bg);
            border: 1px solid var(--transit-border);
            border-radius: 12px;
            padding: 0.58rem 0.9rem;
            font-size: 0.83rem;
            color: var(--transit-ink);
            line-height: 1.55;
        }
        .bus-route-chip {
            display: inline-block;
            background: #DBEAFE;
            border: 1px solid rgba(37, 99, 235, 0.32);
            color: #1E3A8A;
            font-weight: 700;
            font-size: 0.75rem;
            padding: 1px 8px;
            border-radius: 6px;
            margin: 1px 3px 1px 0;
        }
        /* 음성 대본 인용구 영역 (시각적 계층 분리) */
        .mini-script-note {
            margin-top: 0.7rem;
            background-color: #FAF6EE;
            border-left: 3px solid var(--forest-light);
            border-radius: 0 10px 10px 0;
            padding: 0.6rem 0.9rem;
            font-size: 0.86rem;
            color: var(--forest);
            line-height: 1.6;
        }
        .docent-card {
            background: var(--warm-card);
            border: 1.5px solid rgba(224, 90, 71, 0.35);
            border-radius: 24px;
            padding: 1.85rem 2rem;
            box-shadow: 0 10px 28px -8px rgba(224, 90, 71, 0.16);
            margin-top: 1.5rem;
            margin-bottom: 1rem;
        }
        .docent-script-box {
            background: var(--coral-soft);
            border: 1px solid rgba(224, 90, 71, 0.22);
            border-radius: 16px;
            padding: 1.25rem 1.4rem;
            font-size: 0.98rem;
            line-height: 1.85;
            color: var(--ink);
            margin-top: 0.95rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


inject_editorial_css()


# ---------------------------------------------------------
# 1. 안전한 시크릿 로드 & 사이드바 위젯 상태 사전 동기화
# ---------------------------------------------------------
def get_secret_safe(key: str) -> str | None:
    """secrets.toml 파일이 없는 로컬/배포 환경에서도 중단 없이 키를 조회합니다."""
    try:
        val = st.secrets.get(key)
        if val:
            return val
    except Exception:
        pass
    return os.environ.get(key)


google_api_key = get_secret_safe("GEMINI_API_KEY") or get_secret_safe(
    "GOOGLE_API_KEY"
)
tour_api_key = get_secret_safe("TOUR_API_KEY")
tago_api_key = get_secret_safe("TAGO_API_KEY") or tour_api_key

if "pending_sidebar_sync" in st.session_state:
    sync_payload = st.session_state.pop("pending_sidebar_sync")
    for k, v in sync_payload.items():
        st.session_state[k] = v

with st.sidebar:
    st.markdown(
        '<div style="font-size:0.78rem; font-weight:700; color:#57534E;'
        ' letter-spacing:0.04em; margin-bottom:0.4rem;">🔑 API 연동 상태</div>',
        unsafe_allow_html=True,
    )
    if not google_api_key:
        google_api_key = st.text_input("Google Gemini API Key", type="password")
    if not tour_api_key:
        tour_api_key = st.text_input(
            "공공데이터포털 API Key (TourAPI / TAGO)", type="password"
        )
        if not tago_api_key:
            tago_api_key = tour_api_key

    if google_api_key and tour_api_key:
        st.markdown(
            '<div class="api-pill"><span class="pulse-dot"></span><span>Gemini ·'
            " 관광공사 · TAGO 연동 완료</span></div>",
            unsafe_allow_html=True,
        )

if not google_api_key or not tour_api_key:
    st.warning(
        "좌측 사이드바 또는 `.streamlit/secrets.toml`에 두 API 키를 모두 입력해주세요."
    )
    st.stop()

os.environ["GOOGLE_API_KEY"] = google_api_key
os.environ["GEMINI_API_KEY"] = google_api_key
DECODED_TOUR_KEY = unquote(tour_api_key)
DECODED_TAGO_KEY = unquote(tago_api_key or tour_api_key)

BASE_TOUR_URL = "https://apis.data.go.kr/B551011/KorService2"
BASE_TAGO_URL = "https://apis.data.go.kr/1613000/BusSttnInfoInqireService"


# ---------------------------------------------------------
# 2. 한국관광공사 & 국토교통부(TAGO) 실시간 API 조회 함수
# ---------------------------------------------------------
def normalize_place_name(name: str) -> str:
    cleaned = re.sub(r"\([^)]*\)", "", name)
    return re.sub(r"\s+", "", cleaned).strip()


def _safe_fetch_json(
    url: str, params: dict, timeout: int = 10
) -> tuple[dict | None, str | None]:
    """공공데이터포털 API의 XML 오류 응답과 JSON 파싱 오류를 안전하게 처리합니다."""
    try:
        res = requests.get(url, params=params, timeout=timeout)
        res.raise_for_status()
        raw_text = res.text.strip()

        if raw_text.startswith("<"):
            msg_match = re.search(
                r"<(?:returnAuthMsg|errMsg|resultMsg)>([^<]+)</(?:returnAuthMsg|errMsg|resultMsg)>",
                raw_text,
            )
            err_detail = (
                msg_match.group(1).strip() if msg_match else "XML 오류 응답 반환"
            )
            return None, f"공공데이터 API 오류 ({err_detail})"

        data = res.json()
        if not isinstance(data, dict):
            return None, "공공데이터 API 응답 형식이 올바르지 않습니다."

        response_obj = data.get("response")
        if isinstance(response_obj, dict):
            header = response_obj.get("header")
            if isinstance(header, dict):
                result_code = str(header.get("resultCode", "0000"))
                if result_code not in ("0000", "00", ""):
                    result_msg = header.get("resultMsg", "알 수 없는 API 응답 오류")
                    return None, f"공공데이터 API 응답 오류 [{result_code}]: {result_msg}"

        return data, None
    except requests.exceptions.Timeout:
        return None, "공공데이터 API 응답 시간이 초과되었습니다."
    except Exception as e:
        return None, f"공공데이터 API 호출 실패: {e}"


def _extract_api_items(data: dict | None) -> list:
    """
    공공데이터포털 JSON 응답에서 조회 결과가 0건일 때 'items': '' (빈 문자열)로 내려오는 경우와
    단일 dict / list로 내려오는 경우를 모두 안전하게 list로 변환합니다.
    """
    if not isinstance(data, dict):
        return []
    response_obj = data.get("response")
    if not isinstance(response_obj, dict):
        return []
    body_obj = response_obj.get("body")
    if not isinstance(body_obj, dict):
        return []
    items_wrapper = body_obj.get("items")
    if not isinstance(items_wrapper, dict):
        return []
    items = items_wrapper.get("item", [])
    if isinstance(items, dict):
        return [items]
    if isinstance(items, list):
        return items
    return []


@st.cache_data(ttl=86400)
def get_jeonbuk_sigungu_map(api_key: str) -> dict:
    """전북 14개 시군 코드를 API에서 조회하되, 행정구역 표준 순서대로 정렬해 반환합니다."""
    preferred_order = [
        "전주시",
        "군산시",
        "익산시",
        "정읍시",
        "남원시",
        "김제시",
        "완주군",
        "진안군",
        "무주군",
        "장수군",
        "임실군",
        "순창군",
        "고창군",
        "부안군",
    ]
    url = f"{BASE_TOUR_URL}/areaCode2"
    params = {
        "serviceKey": api_key,
        "MobileOS": "ETC",
        "MobileApp": "JeonbukAIPlanner",
        "_type": "json",
        "areaCode": "37",
        "numOfRows": "30",
    }
    data, err = _safe_fetch_json(url, params, timeout=10)
    if err or not data:
        logger.warning("시군구 코드 조회 실패, 기본 목록 사용: %s", err)
        return {}

    items = _extract_api_items(data)
    raw_map = {
        item["name"]: item["code"]
        for item in items
        if isinstance(item, dict) and item.get("name") and item.get("code")
    }

    ordered_map = {}
    for name in preferred_order:
        if name in raw_map:
            ordered_map[name] = raw_map[name]
    for name, code in raw_map.items():
        if name not in ordered_map:
            ordered_map[name] = code
    return ordered_map


def is_url_reachable(url: str) -> bool:
    """공식 홈페이지 도메인이 실제로 살아있고 접속 가능한지 검증합니다."""
    try:
        res = requests.get(
            url,
            timeout=2.5,
            stream=True,
            allow_redirects=True,
            headers={"User-Agent": "Mozilla/5.0"},
        )
        res.close()
        return res.status_code < 400
    except Exception:
        return False


@st.cache_data(ttl=86400)
def get_spot_homepage_url(
    api_key: str, content_id: str, title: str, region_name: str
) -> tuple[str, bool]:
    """TourAPI 공식 홈페이지를 검증 후 반환하며, 만료·접속 불가 시 네이버 장소 검색으로 연결합니다."""
    if content_id:
        url = f"{BASE_TOUR_URL}/detailCommon2"
        params = {
            "serviceKey": api_key,
            "MobileOS": "ETC",
            "MobileApp": "JeonbukAIPlanner",
            "_type": "json",
            "contentId": str(content_id),
        }
        data, err = _safe_fetch_json(url, params, timeout=6)
        if not err and data:
            items = _extract_api_items(data)
            first_item = items[0] if items else None
            if isinstance(first_item, dict):
                hp_raw = first_item.get("homepage", "") or ""
                candidate_url = None

                href_match = re.search(
                    r'href=["\'](https?://[^"\']+)["\']', hp_raw, re.IGNORECASE
                )
                if href_match:
                    candidate_url = href_match.group(1).strip()
                else:
                    url_match = re.search(r'(https?://[^\s<>"\']+)', hp_raw)
                    if url_match:
                        candidate_url = url_match.group(1).strip()

                if candidate_url and is_url_reachable(candidate_url):
                    return candidate_url, True

    search_title = re.sub(r"[()]", " ", title)
    search_title = re.sub(r"\s+", " ", search_title).strip()
    query = quote(f"전북 {region_name} {search_title}")
    return f"https://search.naver.com/search.naver?query={query}", False


@st.cache_data(ttl=86400)
def get_nearby_bus_transit(api_key: str, mapx: str, mapy: str) -> dict | None:
    """
    국토교통부(TAGO) 버스정류소정보 API 연동:
    1) getCrdntPrxmtSttnList: GPS 좌표 반경 500m 이내 가장 가까운 정류소 조회
    2) getSttnThrghRouteList: 해당 정류소를 경유하는 실제 시내·농어촌버스 노선 조회
    """
    if not mapx or not mapy:
        return None
    try:
        lat = float(mapy)
        lon = float(mapx)
        if lat == 0 or lon == 0:
            return None
    except ValueError:
        return None

    sttn_url = f"{BASE_TAGO_URL}/getCrdntPrxmtSttnList"
    sttn_params = {
        "serviceKey": api_key,
        "pageNo": "1",
        "numOfRows": "3",
        "_type": "json",
        "gpsLati": str(lat),
        "gpsLong": str(lon),
    }
    s_data, s_err = _safe_fetch_json(sttn_url, sttn_params, timeout=6)
    if s_err or not s_data:
        return None

    s_items = _extract_api_items(s_data)
    if not s_items or not isinstance(s_items[0], dict):
        return None

    nearest = s_items[0]
    city_code = str(nearest.get("citycode", ""))
    node_id = str(nearest.get("nodeid", ""))
    node_nm = str(nearest.get("nodenm", ""))
    node_no = str(nearest.get("nodeno", ""))

    if not node_nm:
        return None

    routes = []
    if city_code and node_id:
        route_url = f"{BASE_TAGO_URL}/getSttnThrghRouteList"
        route_params = {
            "serviceKey": api_key,
            "pageNo": "1",
            "numOfRows": "15",
            "_type": "json",
            "cityCode": city_code,
            "nodeid": node_id,
        }
        r_data, r_err = _safe_fetch_json(route_url, route_params, timeout=6)
        if not r_err and r_data:
            r_items = _extract_api_items(r_data)
            seen = set()
            for r in r_items:
                if not isinstance(r, dict):
                    continue
                r_no = str(r.get("routeno", "")).strip()
                if r_no and r_no not in seen:
                    seen.add(r_no)
                    routes.append(r_no)

    return {
        "station_name": node_nm,
        "station_no": node_no,
        "routes": routes[:10],
    }


@st.cache_data(ttl=3600)
def fetch_realtime_tour_and_festival(
    api_key: str, region_name: str, sigungu_code: str, base_date: datetime.date
) -> tuple[str, list, list, list, dict, list[str]]:
    context_blocks = []
    festival_list = []
    spot_list = []
    image_spots = []
    coord_map = {}
    api_warnings = []

    query_start_str = (base_date - timedelta(days=30)).strftime("%Y%m%d")
    target_start_str = base_date.strftime("%Y%m%d")
    limit_str = (base_date + timedelta(days=45)).strftime("%Y%m%d")

    common_params = {
        "serviceKey": api_key,
        "MobileOS": "ETC",
        "MobileApp": "JeonbukAIPlanner",
        "_type": "json",
        "areaCode": "37",
    }
    if sigungu_code:
        common_params["sigunguCode"] = sigungu_code

    # 1) 축제·행사 조회
    fest_params = {
        **common_params,
        "eventStartDate": query_start_str,
        "numOfRows": "30",
        "arrange": "A",
    }
    f_data, f_err = _safe_fetch_json(
        f"{BASE_TOUR_URL}/searchFestival2", fest_params, timeout=10
    )
    if f_err:
        api_warnings.append(f"축제 정보 조회 알림: {f_err}")
    elif f_data:
        f_items = _extract_api_items(f_data)
        for item in f_items:
            if not isinstance(item, dict):
                continue
            title = item.get("title", "")
            addr = item.get("addr1", "")
            s_dt = str(item.get("eventstartdate", ""))
            e_dt = str(item.get("eventenddate", "")) or s_dt
            tel = item.get("tel", "")
            content_id = str(item.get("contentid", ""))
            mapx = str(item.get("mapx", ""))
            mapy = str(item.get("mapy", ""))
            img_url = item.get("firstimage", "") or item.get("firstimage2", "")

            if title and mapx and mapy:
                coord_map[normalize_place_name(title)] = {"mapx": mapx, "mapy": mapy}

            if s_dt and e_dt >= target_start_str and s_dt <= limit_str:
                if s_dt <= target_start_str <= e_dt:
                    status_tag = "진행중"
                else:
                    try:
                        d_day = (datetime.strptime(s_dt, "%Y%m%d").date() - base_date).days
                        status_tag = f"D-{d_day} 개최예정"
                    except ValueError:
                        status_tag = "45일 이내 예정"

                festival_list.append({
                    "status": status_tag,
                    "title": title,
                    "addr": addr,
                    "period": f"{s_dt} ~ {e_dt}",
                    "tel": tel,
                    "image": img_url,
                    "content_id": content_id,
                })
                if img_url:
                    image_spots.append(
                        (title, img_url, f"축제·행사 ({status_tag})", content_id)
                    )

                context_blocks.append(
                    f"[축제/행사 - {status_tag}] {title} | 기간: {s_dt}~{e_dt} | 주소: {addr} | 문의: {tel}"
                )

    # 2) 관광지·문화시설·음식점 조회
    spot_params = {
        **common_params,
        "numOfRows": "18",
        "arrange": "Q",
    }
    s_data, s_err = _safe_fetch_json(
        f"{BASE_TOUR_URL}/areaBasedList2", spot_params, timeout=10
    )
    if s_err:
        api_warnings.append(f"관광지 정보 조회 알림: {s_err}")
    elif s_data:
        s_items = _extract_api_items(s_data)
        for item in s_items:
            if not isinstance(item, dict):
                continue
            title = item.get("title", "")
            addr = item.get("addr1", "")
            content_id = str(item.get("contentid", ""))
            mapx = str(item.get("mapx", ""))
            mapy = str(item.get("mapy", ""))
            img_url = item.get("firstimage", "") or item.get("firstimage2", "")
            content_type = item.get("contenttypeid", "")
            type_label = {
                "12": "관광지",
                "14": "문화시설",
                "15": "축제/행사",
                "28": "레포츠",
                "38": "쇼핑",
                "39": "음식점",
            }.get(str(content_type), "명소")

            if title and mapx and mapy:
                coord_map[normalize_place_name(title)] = {"mapx": mapx, "mapy": mapy}

            spot_list.append({
                "type": type_label,
                "title": title,
                "addr": addr,
                "image": img_url,
                "content_id": content_id,
            })
            if img_url:
                image_spots.append((title, img_url, type_label, content_id))

            context_blocks.append(f"[{type_label}] {title} | 주소: {addr}")

    if not context_blocks:
        return (
            f"{region_name} 지역에 대한 실시간 API 조회 결과가 없습니다.",
            festival_list,
            spot_list,
            image_spots,
            coord_map,
            api_warnings,
        )

    return (
        "\n".join(context_blocks),
        festival_list,
        spot_list,
        image_spots,
        coord_map,
        api_warnings,
    )


# ---------------------------------------------------------
# 3. AI 대표 일러스트 & TTS 음성 정제
# ---------------------------------------------------------
def generate_ai_cover_image(
    api_key: str, region: str, theme: str
) -> BytesIO | None:
    try:
        client = genai.Client(api_key=api_key)
        prompt_en = (
            f"A warm, inviting editorial travel illustration of {region} in Jeonbuk, South Korea, "
            f"theme: {theme}. Scenic Korean cultural heritage and nature, vibrant daylight, "
            f"clean modern travel magazine cover art style, no text."
        )
        result = client.models.generate_images(
            model="imagen-3.0-generate-002",
            prompt=prompt_en,
            config=types.GenerateImagesConfig(
                number_of_images=1,
                output_mime_type="image/jpeg",
                aspect_ratio="16:9",
            ),
        )
        for generated_image in result.generated_images:
            return BytesIO(generated_image.image.image_bytes)
    except Exception:
        return None
    return None


def clean_script_for_tts(text: str) -> str:
    script = re.sub(r"\([^)]*\)", "", text)
    script = re.sub(r"\[[^\]]*\]", "", script)
    script = re.sub(r"~+", " ", script)
    script = re.sub(r"[*#>`\-_\"'“”‘’]", " ", script)
    script = re.sub(r"[^가-힣a-zA-Z0-9\s.,!?]", "", script)
    return re.sub(r"\s+", " ", script).strip()


def text_to_speech_bytes(text: str) -> BytesIO:
    tts = gTTS(text=text, lang="ko", slow=False)
    audio_fp = BytesIO()
    tts.write_to_fp(audio_fp)
    audio_fp.seek(0)
    return audio_fp


# ---------------------------------------------------------
# 4. Pydantic 스키마 기반 구조화 출력 & 사전 검증 폴백 체인
# ---------------------------------------------------------
class SpotCaption(BaseModel):
    place_name: str = Field(..., min_length=1, description="실제 장소명")
    caption: str = Field(..., min_length=1, description="해당 장소의 매력을 담은 25자 이내 한 줄 설명")


class ScheduleItem(BaseModel):
    time: str = Field(..., min_length=1, description="방문 시간대 (예: 10:00 - 12:30)")
    place: str = Field(..., min_length=1, description="실제 API 데이터에 있는 장소명")
    activity: str = Field(..., min_length=1, description="핵심 즐길거리 설명")
    transport_tip: str = Field(
        default="",
        description="선택된 이동수단에 맞춘 실제 주소·역·터미널 기반 이동 팁 (근거 없는 버스 번호 생성 금지)",
    )
    spot_audio_script: str = Field(
        ...,
        min_length=1,
        description="해당 장소 도착 시 지정된 말투로 들려주는 2~3문장 분량의 현장 오디오 가이드 대본 (괄호 지문, 물결표(~) 절대 사용 금지)",
    )


class DayPlan(BaseModel):
    day_label: str = Field(..., min_length=1, description="일차 표기 (예: DAY 1)")
    day_title: str = Field(..., min_length=1, description="해당 일차 테마 소제목")
    schedule: List[ScheduleItem] = Field(..., min_length=1, description="시간대별 추천 일정 목록")


class TravelPlanSchema(BaseModel):
    concept_summary: str = Field(
        ...,
        min_length=1,
        description="여행 컨셉을 감성적으로 표현한 한 줄 요약 (큰따옴표 제외)",
    )
    festival_note: str = Field(
        default="",
        description="당일 진행 중이거나 45일 이내 예정된 축제·행사 안내 요약 (조회된 축제가 없으면 빈 문자열 반환)",
    )
    spot_captions: List[SpotCaption] = Field(
        default_factory=list,
        description="추천 스팟 3곳의 장소명과 25자 이내 한 줄 설명 목록",
    )
    days: List[DayPlan] = Field(..., min_length=1, description="일차별 추천 여행 코스")
    docent_spot: str = Field(..., min_length=1, description="메인 스팟 이름")
    docent_script: str = Field(
        ...,
        min_length=1,
        description="지정된 말투를 생생하게 살린 전체 코스 하이라이트 오디오 가이드 구어체 대본 (괄호 지문이나 물결표(~) 절대 사용 금지)",
    )


CANDIDATE_MODELS: List[str] = [
    "gemini-3.8-flash",
    "gemini-3.6-flash",
    "gemini-3.5-flash-lite",
    "gemini-2.5-flash",
]


def resolve_valid_models(api_key: str, candidates: List[str]) -> List[str]:
    """
    현재 API 키로 실제 호출(generateContent) 가능한 모델만 사전 검증해 반환합니다.
    """
    try:
        client = genai.Client(api_key=api_key)
        available = set()
        for m in client.models.list():
            actions = getattr(m, "supported_actions", None) or []
            if "generateContent" in actions and m.name:
                available.add(m.name.removeprefix("models/"))

        valid = [model for model in candidates if model in available]
        skipped = [model for model in candidates if model not in available]

        if skipped:
            logger.warning("현재 API에서 호출 불가하여 제외된 모델: %s", skipped)

        if valid:
            logger.info("활성화된 폴백 체인 모델 순서: %s", valid)
            return valid

        excluded_keywords = ("image", "tts", "audio", "live", "embedding", "robotics")
        auto_flash = sorted(
            [
                m
                for m in available
                if "gemini" in m
                and "flash" in m
                and not any(kw in m for kw in excluded_keywords)
            ],
            reverse=True,
        )[:3]

        if auto_flash:
            logger.warning("후보 모델 불일치로 사용 가능한 Flash 모델 자동 선택: %s", auto_flash)
            return auto_flash

    except Exception as e:
        logger.warning("모델 목록 사전 검증 건너뜀 (%s). 기본 후보 목록을 사용합니다.", e)

    return candidates


def _build_structured_llm(model_name: str, api_key: str) -> Runnable:
    """개별 모델에 with_structured_output()을 먼저 적용합니다."""
    llm = ChatGoogleGenerativeAI(
        model=model_name,
        google_api_key=api_key,
        temperature=0,
        max_retries=1,
        timeout=35,
    )
    return llm.with_structured_output(TravelPlanSchema)


@st.cache_resource
def get_llm_chain(api_key: str) -> Runnable:
    """
    각 모델에 구조화 출력을 개별 적용한 뒤 .with_fallbacks()로 연결합니다.
    """
    valid_models = resolve_valid_models(api_key, CANDIDATE_MODELS)
    structured_llms = [
        _build_structured_llm(model_name, api_key) for model_name in valid_models
    ]

    primary_llm = structured_llms[0]
    fallback_llms = structured_llms[1:]
    llm_with_fallbacks = (
        primary_llm.with_fallbacks(fallback_llms) if fallback_llms else primary_llm
    )

    template = """
당신은 전북특별자치도 14개 시군의 숨은 매력을 안내하는 로컬 여행 플래너이자 오디오 여행 가이드입니다.
반드시 아래 제공된 [한국관광공사 실시간 API 데이터]에 포함된 실제 장소와 축제·행사만을 근거로 현실적인 동선과 해설을 작성하세요.
데이터에 없는 가상의 장소나 축제를 지어내지 마세요.

[한국관광공사 실시간 API 데이터]
{context}

[사용자 여행 조건]
- 희망 지역: {region}
- 여행 시작일: {travel_date} (당일 진행 중이거나 향후 45일 이내 예정된 축제 포함)
- 여행 테마: {theme}
- 일정 및 이동수단: {duration} / {transport}
- 오디오 가이드 말투: {tone}

작성 주의사항:
1. spot_captions에는 코스에 포함된 주요 스팟 3곳의 장소명과 25자 이내 한 줄 매력 설명을 채우세요.
2. [한국관광공사 실시간 API 데이터]에 축제/행사 항목이 없다면 festival_note는 반드시 빈 문자열("")로 두세요.
3. transport_tip에는 선택된 이동수단({transport})에 맞춘 실제 주소·역·터미널 기반 이동 팁을 작성하되, 근거 없는 버스 노선 번호는 절대 지어내지 마세요.
4. spot_audio_script와 docent_script는 지정된 '{tone}' 말투를 살린 생생한 구어체 대본으로 작성하고, 괄호 지문이나 물결표(~)는 절대 사용하지 마세요.
"""
    prompt = ChatPromptTemplate.from_template(template)
    return prompt | llm_with_fallbacks


chain = get_llm_chain(google_api_key)


# ---------------------------------------------------------
# 5. 좌측 사이드바 UI (편집 상태 초기화 및 단방향 상태 관리)
# ---------------------------------------------------------
sigungu_map = get_jeonbuk_sigungu_map(DECODED_TOUR_KEY)
JEONBUK_REGIONS = (
    list(sigungu_map.keys())
    if sigungu_map
    else [
        "전주시",
        "군산시",
        "익산시",
        "정읍시",
        "남원시",
        "김제시",
        "완주군",
        "진안군",
        "무주군",
        "장수군",
        "임실군",
        "순창군",
        "고창군",
        "부안군",
    ]
)

THEME_OPTIONS = [
    "자연/힐링 산책",
    "로컬 미식 투어",
    "역사/문화 탐방",
    "감성 사진/카페",
    "축제/행사 중심 투어",
]
DURATION_OPTIONS = ["당일치기", "1박 2일", "2박 3일"]
TRANSPORT_OPTIONS = ["자차 (렌터카)", "대중교통 (버스/기차)", "도보/자전거"]
TONE_OPTIONS = [
    "친근하고 에너지 넘치는 20대 로컬 크리에이터",
    "차분하고 지적인 박물관 큐레이터",
    "구수한 전라도 사투리를 쓰는 정겨운 로컬 해설사",
    "재치 있고 유머러스한 예능 PD 스타일",
]

DEFAULT_SIDEBAR_STATE = {
    "sb_region": JEONBUK_REGIONS[0],
    "sb_date": datetime.today().date(),
    "sb_theme": THEME_OPTIONS[0],
    "sb_duration": "1박 2일",
    "sb_transport": TRANSPORT_OPTIONS[0],
    "sb_tone": TONE_OPTIONS[0],
    "sb_ai_img": False,
}
for state_key, default_val in DEFAULT_SIDEBAR_STATE.items():
    if state_key not in st.session_state:
        st.session_state[state_key] = default_val

with st.sidebar:
    st.markdown(
        "<hr style='margin:0.4rem 0 1.1rem 0;"
        " border-color:rgba(168,134,96,0.22);'/>",
        unsafe_allow_html=True,
    )
    st.markdown(
        "<div style='font-family:\"Gowun Batang\",serif; font-size:1.12rem;"
        " font-weight:700; color:#1B4332; margin-bottom:0.8rem;'>🎒 여행 조건"
        " 선택</div>",
        unsafe_allow_html=True,
    )

    region = st.selectbox(
        "희망 지역 (전북 14개 시군)", JEONBUK_REGIONS, key="sb_region"
    )
    selected_date = st.date_input(
        "여행 시작일 (진행중 + 45일 이내 축제 조회)", key="sb_date"
    )
    theme = st.selectbox("여행 테마", THEME_OPTIONS, key="sb_theme")

    if hasattr(st, "segmented_control"):
        duration = st.segmented_control(
            "여행 일정",
            DURATION_OPTIONS,
            key="sb_duration",
            selection_mode="single",
        )
        if not duration:
            duration = "1박 2일"
    else:
        duration = st.radio(
            "여행 일정",
            DURATION_OPTIONS,
            key="sb_duration",
            horizontal=True,
        )

    transport = st.selectbox(
        "주요 이동수단", TRANSPORT_OPTIONS, key="sb_transport"
    )
    tone = st.selectbox("오디오 가이드 말투", TONE_OPTIONS, key="sb_tone")
    use_ai_image = st.checkbox(
        "🎨 AI 여행 컨셉 일러스트 추가 생성 (Imagen)", key="sb_ai_img"
    )

    st.markdown("<div style='height:0.4rem;'></div>", unsafe_allow_html=True)
    generate_btn = st.button(
        "✨ 맞춤 여행 코스 & 음성 만들기",
        type="primary",
        use_container_width=True,
    )

# ---------------------------------------------------------
# 6. 메인 콘텐츠 영역: 따뜻한 감성 Hero Header
# ---------------------------------------------------------
st.markdown(
    '<div class="hero-card">'
    '<div class="hero-badge"><span>JEONBUK LOCAL'
    " CURATION</span><span>•</span><span>REAL-TIME AI &amp;"
    " TAGO</span></div>"
    '<h1 class="hero-title">🗺️ 전북특별자치도 실시간 로컬 여행 플래너</h1>'
    '<p class="hero-sub">한국관광공사 실시간 관광·축제 API와 국토교통부'
    " TAGO 버스정류소 데이터, 음성 가이드를 결합한 맞춤형 로컬 여행"
    " 플래너입니다.</p>"
    "</div>",
    unsafe_allow_html=True,
)


# ---------------------------------------------------------
# 7. 데이터 조회 + AI 실행 함수 (TTS/API 예외 독립 처리)
# ---------------------------------------------------------
def run_planner_pipeline(
    target_region: str,
    target_date: datetime.date,
    target_theme: str,
    target_duration: str,
    target_transport: str,
    target_tone: str,
    target_ai_img: bool,
    sync_sidebar: bool = False,
):
    if sync_sidebar:
        st.session_state["pending_sidebar_sync"] = {
            "sb_region": target_region,
            "sb_date": target_date,
            "sb_theme": target_theme,
            "sb_duration": target_duration,
            "sb_transport": target_transport,
            "sb_tone": target_tone,
            "sb_ai_img": target_ai_img,
        }

    sigungu_code = sigungu_map.get(target_region, "")
    end_preview = (target_date + timedelta(days=45)).strftime("%Y.%m.%d")

    with st.spinner(
        f"한국관광공사 API에서 {target_region}의 관광지·좌표·이미지 및 진행중·예정 축제를 조회 중입니다..."
    ):
        (
            realtime_context,
            festivals,
            spot_list,
            image_spots,
            coord_map,
            api_warnings,
        ) = fetch_realtime_tour_and_festival(
            DECODED_TOUR_KEY, target_region, sigungu_code, target_date
        )

    parsed_data = None
    ai_img_bytes = None
    audio_raw_bytes = None
    clean_script = ""
    llm_error = None
    tts_warning = None
    transit_info_map = {}

    with st.spinner(
        "실시간 데이터를 바탕으로 맞춤 여행 코스와 음성 가이드를 생성 중입니다..."
    ):
        try:
            structured_result: TravelPlanSchema = chain.invoke({
                "context": realtime_context,
                "region": target_region,
                "travel_date": target_date.strftime("%Y년 %m월 %d일"),
                "theme": target_theme,
                "duration": target_duration,
                "transport": target_transport,
                "tone": target_tone,
            })

            parsed_data = structured_result.model_dump()
            captions_list = parsed_data.get("spot_captions", [])
            parsed_data["spot_captions"] = {
                item["place_name"]: item["caption"]
                for item in captions_list
                if isinstance(item, dict)
                and item.get("place_name")
                and item.get("caption")
            }

            if parsed_data and "대중교통" in target_transport:
                with st.spinner(
                    "국토교통부(TAGO) API에서 코스별 인근 버스정류소와 경유 노선을 조회 중입니다..."
                ):
                    for day in parsed_data.get("days", []):
                        for item in day.get("schedule", []):
                            p_name = item.get("place", "")
                            norm_p = normalize_place_name(p_name)
                            coords = coord_map.get(norm_p)
                            if not coords and norm_p:
                                for k, v in coord_map.items():
                                    if norm_p in k or k in norm_p:
                                        coords = v
                                        break
                            if coords and norm_p not in transit_info_map:
                                t_info = get_nearby_bus_transit(
                                    DECODED_TAGO_KEY, coords["mapx"], coords["mapy"]
                                )
                                if t_info:
                                    transit_info_map[norm_p] = t_info

            if target_ai_img:
                with st.spinner("AI 여행 컨셉 대표 일러스트를 생성하는 중입니다..."):
                    ai_img = generate_ai_cover_image(
                        google_api_key, target_region, target_theme
                    )
                    if ai_img:
                        ai_img_bytes = ai_img.getvalue()

        except Exception as e:
            logger.exception("여행 코스 구조화 생성 실패")
            llm_error = str(e)

    # TTS 생성은 독립된 예외 처리로 분리해, 음성 변환이 지연되어도 완성된 일정표를 보존
    if parsed_data:
        clean_script = clean_script_for_tts(parsed_data.get("docent_script", ""))
        if clean_script:
            try:
                audio_raw_bytes = text_to_speech_bytes(clean_script).getvalue()
            except Exception as tts_err:
                logger.warning("전체 오디오 가이드 TTS 생성 실패: %s", tts_err)
                tts_warning = (
                    "음성 합성 서버의 일시적인 지연으로 전체 하이라이트 오디오 파일 생성이 건너뛰어졌습니다. "
                    "생성된 일정표와 하단 대본, 개별 장소별 음성 버튼은 정상적으로 이용하실 수 있습니다."
                )

    st.session_state["planner_result"] = {
        "region": target_region,
        "theme": target_theme,
        "duration": target_duration,
        "transport": target_transport,
        "tone": target_tone,
        "target_date": target_date,
        "use_ai_image": target_ai_img,
        "date_range": f"{target_date.strftime('%Y.%m.%d')} ~ {end_preview}",
        "festivals": festivals,
        "spot_list": spot_list,
        "image_spots": image_spots,
        "transit_info_map": transit_info_map,
        "data": parsed_data,
        "clean_script": clean_script,
        "audio_bytes": audio_raw_bytes,
        "ai_img_bytes": ai_img_bytes,
        "llm_error": llm_error,
        "tts_warning": tts_warning,
        "api_warnings": api_warnings,
    }
    st.session_state["spot_audios"] = {}
    st.session_state["active_spot_audio"] = None
    st.session_state["main_autoplay"] = True


if generate_btn:
    run_planner_pipeline(
        region,
        selected_date,
        theme,
        duration,
        transport,
        tone,
        use_ai_image,
        sync_sidebar=False,
    )

if "spot_audios" not in st.session_state:
    st.session_state["spot_audios"] = {}
if "active_spot_audio" not in st.session_state:
    st.session_state["active_spot_audio"] = None


def render_clickable_spot_cards(
    spots_to_show: list, region_name: str, captions_map: dict, norm_caps: dict
):
    """공식 홈페이지(유효성 검증) 또는 네이버 장소 검색 링크가 연결된 3열 포토 카드를 렌더링합니다."""
    cards_list = []
    for title, url, label, content_id in spots_to_show:
        badge_cls = (
            "spot-badge coral"
            if ("음식" in label or "축제" in label)
            else "spot-badge"
        )
        norm_t = normalize_place_name(title)
        desc = (
            captions_map.get(title)
            or norm_caps.get(norm_t)
            or f"{region_name}의 정취를 느낄 수 있는 추천 로컬 스팟"
        )
        target_url, is_official = get_spot_homepage_url(
            DECODED_TOUR_KEY, content_id, title, region_name
        )
        link_label = "🔗 공식 홈페이지" if is_official else "🔗 상세정보 보기"

        cards_list.append(
            f'<a class="spot-card-link" href="{html.escape(target_url)}" target="_blank" rel="noopener noreferrer">'
            f'<div class="spot-img-wrap">'
            f'<img src="{html.escape(url)}" alt="{html.escape(title)}"/>'
            f'<span class="{badge_cls}">{html.escape(label)}</span>'
            f'<span class="spot-link-pill">{link_label} ↗</span>'
            f"</div>"
            f'<div class="spot-body">'
            f'<h4 class="spot-title">{html.escape(title)}</h4>'
            f'<p class="spot-desc">{html.escape(desc)}</p>'
            f"</div>"
            f"</a>"
        )
    gallery_html = (
        '<div class="section-header-row" style="margin-top:0.75rem;">'
        '<h3 style="font-family:\'Gowun Batang\',serif; font-size:1.18rem;'
        ' font-weight:700; color:#292524; margin:0;">📸 추천 코스 주요 스팟'
        " 대표 이미지</h3>"
        '<span style="font-size:0.78rem; color:#57534E;'
        ' font-weight:500;">카드를 클릭하면 해당 장소 홈페이지/상세페이지로'
        " 이동합니다</span>"
        f'</div><div class="spot-grid">{"".join(cards_list)}</div>'
    )
    st.markdown(gallery_html, unsafe_allow_html=True)


# ---------------------------------------------------------
# 8. 저장된 결과 렌더링 (사이드바 편집 상태 vs 본문 확정 결과 분리)
# ---------------------------------------------------------
if "planner_result" in st.session_state:
    res = st.session_state["planner_result"]
    r_region = res["region"]
    r_theme = res["theme"]
    r_duration = res["duration"]
    r_transport = res["transport"]
    r_tone = res["tone"]
    r_date = res["target_date"]
    festivals = res["festivals"]
    spot_list = res.get("spot_list", [])
    image_spots = res["image_spots"]
    transit_info_map = res.get("transit_info_map", {})
    data = res["data"]
    llm_error = res.get("llm_error")
    tts_warning = res.get("tts_warning")
    api_warnings = res.get("api_warnings", [])

    # (0) 현재 확정 결과 표시 바 + 홈 복귀 버튼
    top_bar_col1, top_bar_col2 = st.columns([0.84, 0.16])
    with top_bar_col1:
        st.markdown(
            f'<div class="committed-status-bar">'
            f"<span>✅ <strong>현재 화면 결과 기준:</strong> {html.escape(r_region)} · "
            f"{html.escape(r_theme)} · {html.escape(r_duration)} · "
            f"{html.escape(r_transport)} ({r_date.strftime('%Y.%m.%d')} 출발)</span>"
            f'<span style="font-size:0.76rem; color:#2D6A4F;">※ 사이드바에서 조건을 바꿔도 생성 버튼을 누르기 전까지 이 결과는 유지됩니다</span>'
            f"</div>",
            unsafe_allow_html=True,
        )
    with top_bar_col2:
        if st.button("🏠 처음으로", key="go_home_btn", use_container_width=True):
            del st.session_state["planner_result"]
            st.rerun()

    # 사이드바에서 변경한 미반영 조건(Draft)이 있을 경우 명확한 비교 안내 및 즉시 적용 버튼 노출
    changed_diffs = []
    if region != r_region:
        changed_diffs.append(f"지역: {r_region} → {region}")
    if selected_date != r_date:
        changed_diffs.append(
            f"출발일: {r_date.strftime('%m/%d')} → {selected_date.strftime('%m/%d')}"
        )
    if theme != r_theme:
        changed_diffs.append(f"테마: {r_theme} → {theme}")
    if duration != r_duration:
        changed_diffs.append(f"일정: {r_duration} → {duration}")
    if transport != r_transport:
        changed_diffs.append(f"이동수단: {r_transport} → {transport}")
    if tone != r_tone:
        changed_diffs.append("음성 말투 변경됨")

    if changed_diffs:
        diff_col1, diff_col2 = st.columns([0.76, 0.24])
        with diff_col1:
            st.markdown(
                f'<div class="draft-diff-banner">'
                f"🧭 <strong>사이드바에 아직 적용되지 않은 새 조건이 있습니다:</strong> "
                f"{html.escape(' | '.join(changed_diffs))}<br/>"
                f"<span style='font-size:0.8rem;'>아래는 이전에 생성된 <strong>[{html.escape(r_region)}]</strong> 결과입니다. 새 조건으로 바꾸려면 우측 버튼을 눌러주세요.</span>"
                f"</div>",
                unsafe_allow_html=True,
            )
        with diff_col2:
            if st.button(
                f"🔄 {region} 코스로 새로 만들기",
                key="apply_draft_filters_btn",
                type="primary",
                use_container_width=True,
            ):
                run_planner_pipeline(
                    region,
                    selected_date,
                    theme,
                    duration,
                    transport,
                    tone,
                    use_ai_image,
                    sync_sidebar=False,
                )
                st.rerun()

    # 공공데이터 API 인증/통신 경고 발생 시 사용자 안내
    if api_warnings:
        st.warning(" / ".join(api_warnings))

    # (A) 축제·행사 조회 배너
    with st.expander(
        f"🎪 {r_region} 축제·행사 조회 결과 ({res['date_range']} / 총 {len(festivals)}건)",
        expanded=True,
    ):
        if festivals:
            for f in festivals:
                st.markdown(
                    f"- `[{f['status']}]` **{f['title']}** ({f['period']}) — 📍 {f['addr']} {f['tel']}"
                )
        else:
            st.write(
                "선택일 기준 진행 중이거나 45일 이내에 예정된 해당 시군 축제/행사가 없어 인근 관광지 중심으로 코스를 구성합니다."
            )

    # (예외 처리 분기) 모델 호출 실패 시
    if llm_error:
        if "503" in llm_error or "UNAVAILABLE" in llm_error:
            friendly_msg = (
                "현재 AI 서버에 접속량이 일시적으로 많아 응답이 지연되고 있습니다."
                " 잠시 후 아래 [AI 코스 다시 생성하기] 버튼을 눌러주세요."
            )
        elif "429" in llm_error or "RESOURCE_EXHAUSTED" in llm_error:
            friendly_msg = (
                "일시적으로 API 호출 한도를 초과했습니다. 약 30초 후 다시 시도해"
                " 주세요."
            )
        else:
            friendly_msg = (
                "일시적인 네트워크 또는 모델 응답 지연이 발생했습니다. 다시 시도해"
                " 주세요."
            )

        st.error(f"⚠️ {friendly_msg}")
        if st.button("🔄 AI 코스 다시 생성하기", key="retry_llm_btn"):
            run_planner_pipeline(
                r_region,
                res["target_date"],
                r_theme,
                r_duration,
                r_transport,
                r_tone,
                res["use_ai_image"],
                sync_sidebar=False,
            )
            st.rerun()

        st.markdown(
            '<div class="fallback-raw-card">'
            '<h3 style="font-family:\'Gowun Batang\',serif; font-size:1.22rem;'
            ' font-weight:700; color:#1B4332; margin:0 0 0.4rem 0;">📋 한국관광공사'
            f" 실시간 조회 원문 정보 ({html.escape(r_region)})</h3>"
            '<p style="font-size:0.86rem; color:#57534E; margin-bottom:1rem;">AI'
            " 요약 생성은 지연되었으나, 공공데이터 API에서 실시간으로 조회된 실제"
            " 명소 원문 정보를 먼저 확인하실 수 있습니다.</p>",
            unsafe_allow_html=True,
        )
        if spot_list:
            rows_html = []
            for sp in spot_list:
                rows_html.append(
                    f'<div class="raw-spot-row">'
                    f'<span class="time-badge" style="margin-right:8px;">{html.escape(sp["type"])}</span>'
                    f'<strong>{html.escape(sp["title"])}</strong>'
                    f'<span style="color:#57534E; font-size:0.84rem; margin-left:8px;">📍 {html.escape(sp["addr"])}</span>'
                    f"</div>"
                )
            st.markdown("".join(rows_html) + "</div>", unsafe_allow_html=True)
        else:
            st.markdown(
                "<p>조회된 관광지 원문 데이터가 없습니다.</p></div>",
                unsafe_allow_html=True,
            )

        if image_spots:
            render_clickable_spot_cards(image_spots[:3], r_region, {}, {})

    # 정상 AI 결과 렌더링
    elif data:
        if res.get("ai_img_bytes"):
            st.image(
                res["ai_img_bytes"],
                caption=f"🎨 AI 생성 대표 일러스트: {r_region} {r_theme}",
                use_container_width=True,
            )

        concept_text = html.escape(
            data.get(
                "concept_summary",
                f"{r_region}의 매력을 만나는 {r_duration} 로컬 여행",
            )
        )
        festival_note = (
            html.escape(data.get("festival_note", "")) if festivals else ""
        )
        spot_captions = data.get("spot_captions", {})

        # (B) 지역 헤더 + 컨셉 인용구 카드
        header_and_concept_html = (
            f'<div class="section-header-row">'
            f'<h2 class="section-main-title">📍 {html.escape(r_region)} · {html.escape(r_theme)} ({html.escape(r_duration)})</h2>'
            f'<span class="meta-pill">{html.escape(r_transport)} · {html.escape(r_duration)}</span>'
            f"</div>"
            f'<div class="concept-quote-card">'
            f'<span class="concept-label">1. 여행 컨셉 한 줄 요약</span>'
            f'<blockquote class="concept-quote">“{concept_text}”</blockquote>'
            f"</div>"
        )
        st.markdown(header_and_concept_html, unsafe_allow_html=True)

        # (C) 상단 즉시 재생 오디오 가이드 바
        if res.get("audio_bytes"):
            docent_spot = html.escape(data.get("docent_spot", r_region))
            st.markdown(
                '<div class="audio-banner-header">'
                '<span style="font-size:0.9rem; font-weight:700; color:#C84B39;">🎧'
                f" 전체 하이라이트 음성 가이드 · {docent_spot}</span>"
                f'<span class="docent-tag">{html.escape(r_tone)}</span>'
                "</div>",
                unsafe_allow_html=True,
            )
            main_auto = st.session_state.get("main_autoplay", False)
            st.audio(res["audio_bytes"], format="audio/mp3", autoplay=main_auto)
            if main_auto:
                st.session_state["main_autoplay"] = False
        elif tts_warning:
            st.info(f"🔇 {tts_warning}")

        # (D) 추천 코스 주요 스팟 3열 포토 카드
        selected_place_names = {
            normalize_place_name(item.get("place", ""))
            for day in data.get("days", [])
            for item in day.get("schedule", [])
        }
        selected_place_names.add(normalize_place_name(data.get("docent_spot", "")))
        norm_captions = {
            normalize_place_name(k): v for k, v in spot_captions.items()
        }

        matched_images = []
        for title, url, label, content_id in image_spots:
            norm_title = normalize_place_name(title)
            if norm_title and (
                norm_title in selected_place_names or norm_title in norm_captions
            ):
                matched_images.append((title, url, label, content_id))

        display_images = matched_images[:3] if matched_images else image_spots[:3]

        if display_images:
            render_clickable_spot_cards(
                display_images, r_region, spot_captions, norm_captions
            )

        # (E) 2. 시간대별 추천 코스 + TAGO 실시간 버스정류소 정보 + 시안 동일 카드 내부 코랄 알약 음성 버튼
        st.markdown(
            '<h3 style="font-family:\'Gowun Batang\',serif; font-size:1.22rem;'
            ' font-weight:700; color:#1B4332; margin:1.2rem 0 0.4rem 0;">2. 시간대별'
            " 추천 코스 (장소별 음성 해설 지원)</h3>",
            unsafe_allow_html=True,
        )
        if festival_note:
            st.markdown(
                f'<div class="festival-note-box">※ 축제·행사 안내: {festival_note}</div>',
                unsafe_allow_html=True,
            )

        for d_idx, day in enumerate(data.get("days", [])):
            d_label = html.escape(day.get("day_label", f"DAY {d_idx + 1}"))
            d_title = html.escape(day.get("day_title", ""))
            st.markdown(
                f'<div class="day-header"><span class="day-pill">{d_label}</span><h4 class="day-title">{d_title}</h4></div>',
                unsafe_allow_html=True,
            )

            for s_idx, item in enumerate(day.get("schedule", [])):
                t_str = html.escape(item.get("time", ""))
                p_raw = item.get("place", "")
                p_str = html.escape(p_raw)
                a_str = html.escape(item.get("activity", ""))
                tip_str = html.escape(item.get("transport_tip", ""))
                raw_spot_script = item.get("spot_audio_script") or (
                    f"{p_raw}에 오신 것을 환영합니다. {item.get('activity', '')}"
                )
                clean_spot_script = clean_script_for_tts(raw_spot_script)

                tip_block = (
                    f'<br/><strong style="color:#1B4332;">이동 팁:</strong> {tip_str}'
                    if tip_str
                    else ""
                )

                tago_block = ""
                t_info = transit_info_map.get(normalize_place_name(p_raw))
                if t_info:
                    st_name = html.escape(t_info["station_name"])
                    st_no = (
                        f" ({html.escape(t_info['station_no'])})"
                        if t_info.get("station_no")
                        else ""
                    )
                    routes = t_info.get("routes", [])
                    if routes:
                        chips = "".join(
                            f'<span class="bus-route-chip">{html.escape(r)}번</span>'
                            for r in routes
                        )
                        route_text = f" · 경유 버스: {chips}"
                    else:
                        route_text = " (반경 500m 이내 정류소)"
                    tago_block = (
                        f'<div class="tago-transit-box">'
                        f"🚏 <strong>인근 정류소 (TAGO 실시간):</strong> {st_name}{st_no}{route_text}"
                        f"</div>"
                    )

                spot_key = f"spot_{d_idx}_{s_idx}"

                with st.container(border=True):
                    top_col, btn_col = st.columns([0.76, 0.24])
                    with top_col:
                        st.markdown(
                            '<span class="timeline-card-marker" style="display:none;"></span>'
                            '<div class="timeline-top" style="margin-bottom:0.2rem;">'
                            '<div style="display:flex; align-items:center; gap:9px; flex-wrap:wrap;">'
                            f'<span class="time-badge">{t_str}</span>'
                            f'<span class="place-name">{p_str}</span>'
                            "</div>"
                            "</div>",
                            unsafe_allow_html=True,
                        )
                    with btn_col:
                        if st.button(
                            "▶ 현장 음성 듣기",
                            key=f"btn_{spot_key}",
                            use_container_width=True,
                        ):
                            if spot_key not in st.session_state["spot_audios"]:
                                with st.spinner("음성 생성 중..."):
                                    try:
                                        st.session_state["spot_audios"][spot_key] = (
                                            text_to_speech_bytes(
                                                clean_spot_script
                                            ).getvalue()
                                        )
                                    except Exception as spot_tts_err:
                                        logger.warning(
                                            "장소별 TTS 생성 실패 (%s): %s",
                                            p_raw,
                                            spot_tts_err,
                                        )
                                        st.warning(
                                            "음성 변환 서버가 일시적으로 지연되고 있습니다. 잠시 후 다시 눌러주세요."
                                        )
                            if spot_key in st.session_state["spot_audios"]:
                                st.session_state["active_spot_audio"] = spot_key

                    st.markdown(
                        f'<p class="timeline-desc"><strong style="color:#292524;">핵심 즐길거리:</strong> {a_str}{tip_block}</p>'
                        f"{tago_block}"
                        f'<div class="mini-script-note">💬 <em>“{html.escape(clean_spot_script)}”</em></div>',
                        unsafe_allow_html=True,
                    )

                    if spot_key in st.session_state["spot_audios"]:
                        is_active = (
                            st.session_state.get("active_spot_audio") == spot_key
                        )
                        st.audio(
                            st.session_state["spot_audios"][spot_key],
                            format="audio/mp3",
                            autoplay=is_active,
                        )
                        if is_active:
                            st.session_state["active_spot_audio"] = None

        # (F) 3. 메인 스팟 오디오 가이드 전체 대본 카드
        docent_spot = html.escape(data.get("docent_spot", r_region))
        clean_script = res.get("clean_script", "")

        docent_html = (
            '<div class="docent-card">'
            '<div style="display:flex; align-items:center;'
            ' justify-content:space-between; flex-wrap:wrap; gap:8px;">'
            '<h3 style="font-family:\'Gowun Batang\',serif; font-size:1.18rem;'
            ' font-weight:700; color:#E05A47; margin:0;">🎧 3. 메인 스팟 음성'
            f" 가이드 전체 대본 · {docent_spot}</h3>"
            f'<span class="docent-tag">{html.escape(r_tone)}</span>'
            "</div>"
            f'<div class="docent-script-box">“{html.escape(clean_script)}”</div>'
            "</div>"
        )
        st.markdown(docent_html, unsafe_allow_html=True)

# ---------------------------------------------------------
# 9. 초기 랜딩 페이지 (첫 방문 시 서비스 소개 + 14개 시군 칩 클릭 + 원클릭 체험)
# ---------------------------------------------------------
else:
    st.markdown(
        '<div class="landing-grid">'
        '<div class="landing-feature-card">'
        '<div class="landing-icon-box">📡</div>'
        '<h3 class="landing-card-title">실시간 공공데이터·교통 연동</h3>'
        '<p class="landing-card-desc">한국관광공사 TourAPI의 실제 관광지·축제와'
        " 국토교통부 TAGO 버스정류소·노선 정보를 실시간으로 결합해 근거 있는"
        " 일정을 설계합니다.</p>"
        "</div>"
        '<div class="landing-feature-card">'
        '<div class="landing-icon-box">🗺️</div>'
        '<h3 class="landing-card-title">테마·일정별 맞춤 로컬 동선</h3>'
        '<p class="landing-card-desc">자연·미식·역사·카페·축제 등 원하는 테마와'
        " 이동수단을 고르면 시간대별 최적 코스와 공식 홈페이지 링크를 한눈에"
        " 정리합니다.</p>"
        "</div>"
        '<div class="landing-feature-card">'
        '<div class="landing-icon-box">🎧</div>'
        '<h3 class="landing-card-title">맞춤 말투 AI 음성 가이드</h3>'
        '<p class="landing-card-desc">전라도 사투리 해설사부터 박물관 큐레이터,'
        " 로컬 크리에이터까지 선택한 말투로 생생한 현장 음성 가이드를 바로"
        " 들려드립니다.</p>"
        "</div>"
        "</div>"
        '<div class="landing-guide-banner">'
        '<div style="font-size:0.78rem; font-weight:700; color:#A7F3D0;'
        ' letter-spacing:0.04em; margin-bottom:0.35rem;">JEONBUK 14 CITIES &amp;'
        " COUNTIES</div>"
        '<div style="font-family:\'Gowun Batang\',serif; font-size:1.18rem;'
        ' font-weight:700; margin-bottom:0.4rem;">전북특별자치도 14개 시군 어디든'
        " 나만의 로컬 여정을 시작해 보세요</div>"
        '<div style="font-size:0.88rem; color:#E5E7EB; line-height:1.6;">아래'
        " <b>14개 시군 버튼</b>을 클릭하면 해당 지역의 맞춤 코스가 바로"
        " 생성되며, 왼쪽 사이드바에서 세부 조건을 직접 바꿀 수도 있습니다.</div>"
        "</div>",
        unsafe_allow_html=True,
    )

    for row_start in range(0, len(JEONBUK_REGIONS), 7):
        row_regions = JEONBUK_REGIONS[row_start : row_start + 7]
        cols = st.columns(7)
        for idx, reg_name in enumerate(row_regions):
            with cols[idx]:
                if st.button(
                    f"📍 {reg_name}",
                    key=f"region_chip_{reg_name}",
                    use_container_width=True,
                ):
                    run_planner_pipeline(
                        reg_name,
                        selected_date,
                        theme,
                        duration,
                        transport,
                        tone,
                        use_ai_image,
                        sync_sidebar=True,
                    )
                    st.rerun()

    st.markdown(
        '<div style="font-family:\'Gowun Batang\',serif; font-size:1.12rem;'
        ' font-weight:700; color:#1B4332; margin:1.25rem 0 0.75rem 0;">⚡ 원클릭'
        " 인기 추천 코스 바로 체험하기</div>",
        unsafe_allow_html=True,
    )
    q_col1, q_col2, q_col3 = st.columns(3)
    with q_col1:
        if st.button(
            "🏛️ 전주시 · 역사/문화 (1박 2일)",
            key="preset_jeonju",
            use_container_width=True,
        ):
            run_planner_pipeline(
                "전주시",
                datetime.today().date(),
                "역사/문화 탐방",
                "1박 2일",
                "대중교통 (버스/기차)",
                "구수한 전라도 사투리를 쓰는 정겨운 로컬 해설사",
                False,
                sync_sidebar=True,
            )
            st.rerun()
    with q_col2:
        if st.button(
            "🌊 군산시 · 감성 사진/카페 (당일치기)",
            key="preset_gunsan",
            use_container_width=True,
        ):
            run_planner_pipeline(
                "군산시",
                datetime.today().date(),
                "감성 사진/카페",
                "당일치기",
                "도보/자전거",
                "친근하고 에너지 넘치는 20대 로컬 크리에이터",
                False,
                sync_sidebar=True,
            )
            st.rerun()
    with q_col3:
        if st.button(
            "⛰️ 남원시 · 자연/힐링 (1박 2일)",
            key="preset_namwon",
            use_container_width=True,
        ):
            run_planner_pipeline(
                "남원시",
                datetime.today().date(),
                "자연/힐링 산책",
                "1박 2일",
                "자차 (렌터카)",
                "차분하고 지적인 박물관 큐레이터",
                False,
                sync_sidebar=True,
            )
            st.rerun()