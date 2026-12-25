import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from html import escape

# 큰 전공 범주 — 위에서부터 우선순위로 키워드 매칭. KECO 코드 대신
# degree/faculty/major 텍스트를 직관적 학부 단위로 묶는다. (#37)
# 매핑 표는 '회사 소개서' 기준으로 추후 조정 가능.
_MAJOR_CATEGORIES = [
    ("법/행정",   ["법학", "법무", "소송", "행정", "법행정", "공공인재", "정경", "법정"]),
    ("신학",      ["신학", "기독교"]),
    ("농학(농대)", ["농학", "원예", "식물", "육종"]),
    ("경영(상대)", ["경영", "경제", "세무", "회계", "컨설팅", "매니지먼트", "무역", "마케팅", "금융", "경상"]),
    ("공학(공대)", ["공학", "공과", "전자", "기계", "건축", "화학", "조선", "토목", "산업",
                  "금속", "시스템", "정보통신", "컴퓨터", "설계", "건설", "제어", "전기"]),
]
_MAJOR_FALLBACK = "기타"
# 화면 노출 순서: 큰 학부 → 고졸 → 기타
_MAJOR_DISPLAY_ORDER = [
    "공학(공대)", "경영(상대)", "농학(농대)", "법/행정", "신학", "고졸", _MAJOR_FALLBACK,
]
_MAJOR_COLORS = {
    "공학(공대)": "#2563eb", "경영(상대)": "#0d9488", "농학(농대)": "#65a30d",
    "법/행정": "#9333ea", "신학": "#db2777", "고졸": "#64748b", _MAJOR_FALLBACK: "#94a3b8",
}


def _major_category(degree, faculty, major, level) -> str:
    text = " ".join(
        str(x) for x in (degree, faculty, major)
        if x is not None and str(x) not in ("", "nan")
    )
    if "고졸" in str(level) or "고졸" in text:
        return "고졸"
    for label, kws in _MAJOR_CATEGORIES:
        if any(k in text for k in kws):
            return label
    return _MAJOR_FALLBACK


def _render_education_summary(df: pd.DataFrame) -> None:
    """Render headcount by big, intuitive major categories (#37).

    KECO 코드 대신 degree/faculty/major를 큰 학부 범주로 묶어 인원을 집계하고,
    반응형 미디어쿼리 + 인터랙션(막대 애니메이션/hover) CSS로 표시한다.
    """
    required = {"employee_id", "level", "degree"}
    if df.empty or not required.issubset(df.columns):
        st.info("학력 집계를 만들 데이터가 아직 없습니다.")
        return

    work = df.copy()
    for col in ("level", "degree", "faculty", "major"):
        if col not in work.columns:
            work[col] = ""
    work["level"] = work["level"].fillna("").replace({"-": ""})
    work["category"] = work.apply(
        lambda r: _major_category(r["degree"], r["faculty"], r["major"], r["level"]),
        axis=1,
    )

    total_people = work["employee_id"].nunique()
    # 범주별 인원(중복 학력은 distinct 직원으로 카운트 — 복수전공/대학원은 여러 범주에 등장 가능)
    cat_people = work.groupby("category")["employee_id"].nunique()
    # 범주 × 학위 분포 (학사/석사/박사/전문학사/고졸)
    level_norm = work["level"].replace({"": "기타"})
    cat_level = work.groupby(["category", level_norm.rename("lv")])["employee_id"].nunique()

    max_count = int(cat_people.max()) if len(cat_people) else 0
    cards = []
    for cat in _MAJOR_DISPLAY_ORDER:
        n = int(cat_people.get(cat, 0))
        if n == 0:
            continue
        color = _MAJOR_COLORS.get(cat, "#94a3b8")
        pct = (n / max_count * 100) if max_count else 0
        share = (n / total_people * 100) if total_people else 0
        lv_chips = []
        for lv, cnt in cat_level.get(cat, pd.Series(dtype=int)).sort_values(ascending=False).items():
            lv_chips.append(f'<span class="edu-lv">{escape(str(lv))} {int(cnt)}</span>')
        cards.append(f"""
            <div class="edu-row" style="--bar:{pct:.1f}%; --c:{color};">
                <div class="edu-head">
                    <span class="edu-name">{escape(cat)}</span>
                    <span class="edu-count">{n}명 <em>· {share:.0f}%</em></span>
                </div>
                <div class="edu-track"><div class="edu-bar"></div></div>
                <div class="edu-lvs">{''.join(lv_chips)}</div>
            </div>
        """)

    used_cats = int((cat_people > 0).sum())
    html = f"""
    <style>
        .edu-wrap {{
            font-family: 'Noto Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif;
            color: #1f2937; padding: 6px 2px 2px;
        }}
        .edu-grid {{ display: flex; flex-direction: column; gap: 14px; }}
        .edu-row {{
            background: #fff; border: 1px solid #e5e7eb; border-radius: 16px;
            padding: 14px 16px; box-shadow: 0 6px 18px rgba(15,23,42,0.05);
            transition: transform .2s ease, box-shadow .2s ease, border-color .2s ease;
        }}
        .edu-row:hover {{
            transform: translateY(-3px); border-color: var(--c);
            box-shadow: 0 14px 30px rgba(15,23,42,0.10);
        }}
        .edu-head {{ display: flex; justify-content: space-between; align-items: baseline; gap: 10px; }}
        .edu-name {{ font-size: 17px; font-weight: 800; color: #0f172a; }}
        .edu-count {{ font-size: 15px; font-weight: 800; color: var(--c); white-space: nowrap; }}
        .edu-count em {{ font-style: normal; font-weight: 700; color: #64748b; font-size: 12px; }}
        .edu-track {{
            margin: 10px 0 10px; height: 12px; border-radius: 999px;
            background: #eef2f7; overflow: hidden;
        }}
        .edu-bar {{
            height: 100%; width: var(--bar); border-radius: 999px;
            background: linear-gradient(90deg, var(--c), color-mix(in srgb, var(--c) 55%, white));
            transform-origin: left center; animation: eduGrow 0.9s cubic-bezier(.2,.8,.2,1) both;
        }}
        @keyframes eduGrow {{ from {{ transform: scaleX(0); }} to {{ transform: scaleX(1); }} }}
        .edu-lvs {{ display: flex; flex-wrap: wrap; gap: 6px; }}
        .edu-lv {{
            font-size: 11px; font-weight: 700; color: #334155;
            background: #f1f5f9; border: 1px solid #e2e8f0;
            border-radius: 999px; padding: 3px 9px;
            transition: background .15s ease, color .15s ease;
        }}
        .edu-row:hover .edu-lv {{ background: color-mix(in srgb, var(--c) 12%, white); color: var(--c); }}
        @media (max-width: 640px) {{
            .edu-name {{ font-size: 15px; }}
            .edu-count {{ font-size: 13px; }}
            .edu-row {{ padding: 12px; border-radius: 12px; }}
            .edu-track {{ height: 10px; }}
        }}
        @media (prefers-reduced-motion: reduce) {{
            .edu-bar {{ animation: none; }}
            .edu-row {{ transition: none; }}
        }}
    </style>
    <div class="edu-wrap"><div class="edu-grid">{''.join(cards)}</div></div>
    """

    st.caption("KECO 코드 대신 큰 전공 범주(학부 단위)로 묶어 인원을 집계했습니다. 막대를 마우스로 올리면 강조됩니다.")
    summary_cols = st.columns(3)
    summary_cols[0].metric("전체 인원", f"{total_people}명")
    summary_cols[1].metric("전공 범주", f"{used_cats}개")
    top_cat = cat_people.idxmax() if len(cat_people) else "-"
    summary_cols[2].metric("최다 범주", f"{top_cat}")

    components.html(html, height=min(1200, 140 + used_cats * 120), scrolling=True)

    with st.expander("세부 전공 → 범주 매핑 보기"):
        detail = (
            work.groupby(["category", "degree", "faculty", "major"], dropna=False)["employee_id"]
            .nunique().reset_index(name="인원")
            .sort_values(["category", "인원"], ascending=[True, False], ignore_index=True)
        )
        st.dataframe(detail, hide_index=True, width="stretch")
