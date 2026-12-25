import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
import db
from html import escape

# 직급 서열 (위 = 상위, 아래 = 하위). substring 매칭이라 더 구체적인
# 토큰(예: 주임연구원)을 더 일반적인 토큰(주임/연구원)보다 먼저 둬야 한다.
_TITLE_ORDER = [
        "원장", "대표", "사장", "부사장", "부원장", "전무", "상무", "이사",
        "본부장", "실장", "부장",
        "수석", "책임연구원", "선임연구원", "전임연구원", "주임연구원", "연구원",
        "팀장", "차장", "과장", "대리", "주임", "위원", "사원",
]


def _title_rank(title: str) -> int:
        # 부분 문자열 매칭이라 '부원장'이 '원장'에, '주임연구원'이 '주임'에
        # 잘못 걸린다. 후보 중 가장 구체적인(긴) 토큰을 골라 서열을 매긴다.
        text = str(title)
        best_idx, best_len = len(_TITLE_ORDER), -1
        for idx, token in enumerate(_TITLE_ORDER):
                if token in text and len(token) > best_len:
                        best_idx, best_len = idx, len(token)
        return best_idx


# 3대 본부(원가/건설/학술) 위주 재편. '회사 소개서' 실제 조직도 확정 시
# 이 매핑만 수정하면 화면 전체가 따라간다. (#36)
_HQ_ORDER = ["원장실", "원가본부", "건설본부", "학술본부", "경영지원", "기타"]
_DEPT_TO_HQ = {
        "원장":        "원장실",
        "원가분석":    "원가본부",
        "건설사업":    "건설본부",
        "품질관리":    "건설본부",
        "학술사업":    "학술본부",
        "학술연구":    "학술본부",
        "갈등조정중재": "학술본부",
        "경영기획":    "경영지원",
        "전략기획":    "경영지원",
}


def _hq_for(dept: str) -> str:
        return _DEPT_TO_HQ.get(str(dept).strip(), "기타")


def _hq_rank(hq: str) -> int:
        try:
                return _HQ_ORDER.index(hq)
        except ValueError:
                return len(_HQ_ORDER)


def _render_employee_org_chart(df: pd.DataFrame) -> None:
        """Render a 본부 → 부서 → 인원 org chart from the current employee table.

        - 직급순 하향식: 상위 직급이 위, 하위 직급이 아래 (_TITLE_ORDER).
        - 3대 본부(원가/건설/학술) 위주 그룹핑 (_DEPT_TO_HQ).
        - 세트 연계: 직원 → 보유 자격증 → 연관 업무기준 (db.fetch_employee_set_summary).
        - 본부 단위 아코디언(<details>) + 반응형/모바일 미디어쿼리.
        """
        if df.empty or not {"name", "dept", "title"}.issubset(df.columns):
                st.info("조직도를 만들 직원 데이터가 아직 없습니다.")
                return

        chart_df = df[["employee_id", "name", "dept", "title"]].copy()
        chart_df["dept"] = chart_df["dept"].replace({"-": None}).fillna("부서 미지정")
        chart_df["title"] = chart_df["title"].replace({"-": None}).fillna("직책 미지정")
        chart_df["hq"] = chart_df["dept"].map(_hq_for)
        chart_df["rank"] = chart_df["title"].map(_title_rank)

        # 세트 연계 요약 (직원 → 자격증 → 업무기준). 조회 실패해도 조직도는 그린다.
        try:
                set_df = db.fetch_employee_set_summary().set_index("employee_id")
                set_map = set_df.to_dict("index")
        except Exception:
                set_map = {}

        # 본부 → (가장 높은 직급 우선) 정렬, 본부 내 부서 → 직급 → 이름.
        chart_df = chart_df.sort_values(
                by=["hq", "dept", "rank", "name"],
                key=lambda col: col.map(_hq_rank) if col.name == "hq" else (
                        col if col.name == "rank" else col.astype(str)
                ),
                kind="stable",
        )

        dept_count = chart_df["dept"].nunique(dropna=False)
        hq_count = chart_df["hq"].nunique(dropna=False)
        employee_count = len(chart_df)
        certified = sum(1 for v in set_map.values() if (v.get("cert_count") or 0) > 0)

        def _employee_card(row) -> str:
                info = set_map.get(row["employee_id"], {})
                cert_n = int(info.get("cert_count") or 0)
                work_n = int(info.get("work_count") or 0)
                names = info.get("cert_names")
                names = names if isinstance(names, str) else ""
                set_chips = []
                if cert_n:
                        set_chips.append(f'<span class="org-chip chip-cert">자격증 {cert_n}</span>')
                if work_n:
                        set_chips.append(f'<span class="org-chip chip-work">업무기준 {work_n}</span>')
                if not set_chips:
                        set_chips.append('<span class="org-chip chip-none">연계 자격증 없음</span>')
                certline = (
                        f'<div class="org-employee-certs" title="{escape(names)}">{escape(names)}</div>'
                        if names else ""
                )
                return f"""
                                <div class=\"org-employee\">
                                    <div class=\"org-employee-name\">{escape(str(row['name']))}</div>
                                    <div class=\"org-employee-meta\">
                                        <span>{escape(str(row['title']))}</span>
                                        <span>{escape(str(row['employee_id']))}</span>
                                    </div>
                                    <div class=\"org-employee-set\">{''.join(set_chips)}</div>
                                    {certline}
                                </div>
                                """

        hq_blocks = []
        for hq, hq_group in chart_df.groupby("hq", sort=False):
                dept_blocks = []
                for dept, group in hq_group.groupby("dept", sort=False):
                        employees = [_employee_card(row) for _, row in group.iterrows()]
                        dept_blocks.append(
                                f"""
                        <section class=\"org-dept\">
                            <div class=\"org-dept-header\">
                                <div class=\"org-dept-name\">{escape(str(dept))}</div>
                                <div class=\"org-dept-count\">{len(group)}명</div>
                            </div>
                            <div class=\"org-employee-list\">{''.join(employees)}</div>
                        </section>
                                """
                        )
                hq_blocks.append(
                        f"""
                <details class=\"org-hq\" open>
                    <summary class=\"org-hq-summary\">
                        <span class=\"org-hq-name\">{escape(str(hq))}</span>
                        <span class=\"org-hq-count\">{len(hq_group)}명 · 부서 {hq_group['dept'].nunique()}개</span>
                        <span class=\"org-hq-caret\">▾</span>
                    </summary>
                    <div class=\"org-grid\">{''.join(dept_blocks)}</div>
                </details>
                        """
                )

        html = f"""
        <style>
            .org-wrap {{
                font-family: 'Noto Sans KR', 'Apple SD Gothic Neo', 'Malgun Gothic', sans-serif;
                color: #1f2937;
                padding: 8px 4px 0;
            }}
            .org-summary {{
                background: linear-gradient(135deg, #f8fafc 0%, #eef6ff 100%);
                border: 1px solid #dbe7f3;
                border-radius: 22px;
                padding: 20px 22px;
                box-shadow: 0 10px 30px rgba(15, 23, 42, 0.06);
            }}
            .org-kicker {{
                display: inline-block;
                font-size: 12px;
                font-weight: 700;
                letter-spacing: 0.04em;
                color: #2563eb;
                background: rgba(37, 99, 235, 0.1);
                border-radius: 999px;
                padding: 5px 10px;
                margin-bottom: 10px;
            }}
            .org-title {{
                font-size: 28px;
                font-weight: 800;
                margin: 0;
                line-height: 1.2;
            }}
            .org-desc {{
                margin-top: 8px;
                color: #475569;
                font-size: 14px;
            }}
            .org-stats {{
                display: flex;
                gap: 10px;
                flex-wrap: wrap;
                margin-top: 14px;
            }}
            .org-stat {{
                background: rgba(255, 255, 255, 0.8);
                border: 1px solid #dbe7f3;
                color: #0f172a;
                border-radius: 999px;
                padding: 6px 12px;
                font-size: 13px;
                font-weight: 700;
            }}
            .org-rail {{
                position: relative;
                margin: 18px 0 8px;
                padding-left: 18px;
            }}
            .org-rail::before {{
                content: '';
                position: absolute;
                left: 6px;
                top: 0;
                bottom: 0;
                width: 2px;
                background: linear-gradient(to bottom, #93c5fd, #cbd5e1);
            }}
            .org-root {{
                position: relative;
                background: #0f172a;
                color: white;
                border-radius: 18px;
                padding: 14px 18px;
                margin-left: 18px;
                width: fit-content;
                box-shadow: 0 8px 24px rgba(15, 23, 42, 0.12);
            }}
            .org-root::before {{
                content: '';
                position: absolute;
                left: -18px;
                top: 50%;
                width: 18px;
                height: 2px;
                background: #93c5fd;
            }}
            .org-root-title {{
                font-size: 15px;
                font-weight: 800;
            }}
            .org-root-sub {{
                margin-top: 3px;
                font-size: 12px;
                color: rgba(255, 255, 255, 0.72);
            }}
            .org-grid {{
                display: grid;
                grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
                gap: 16px;
                margin-top: 18px;
            }}
            .org-dept {{
                position: relative;
                background: white;
                border: 1px solid #e5e7eb;
                border-radius: 20px;
                padding: 16px;
                box-shadow: 0 8px 24px rgba(15, 23, 42, 0.05);
            }}
            .org-dept::before {{
                content: '';
                position: absolute;
                left: 18px;
                top: -18px;
                width: 2px;
                height: 18px;
                background: #93c5fd;
            }}
            .org-dept-header {{
                display: flex;
                justify-content: space-between;
                align-items: center;
                gap: 12px;
                margin-bottom: 12px;
            }}
            .org-dept-name {{
                font-size: 18px;
                font-weight: 800;
                color: #0f172a;
            }}
            .org-dept-count {{
                font-size: 12px;
                font-weight: 700;
                color: #1d4ed8;
                background: #eff6ff;
                border-radius: 999px;
                padding: 4px 10px;
                white-space: nowrap;
            }}
            .org-employee-list {{
                display: flex;
                flex-direction: column;
                gap: 10px;
            }}
            .org-employee {{
                position: relative;
                background: linear-gradient(180deg, #ffffff 0%, #f8fafc 100%);
                border: 1px solid #e5e7eb;
                border-radius: 16px;
                padding: 12px 14px 12px 16px;
            }}
            .org-employee::before {{
                content: '';
                position: absolute;
                left: -16px;
                top: 50%;
                width: 16px;
                height: 2px;
                background: #cbd5e1;
            }}
            .org-employee-name {{
                font-size: 16px;
                font-weight: 800;
                color: #111827;
            }}
            .org-employee-meta {{
                display: flex;
                gap: 8px;
                flex-wrap: wrap;
                margin-top: 8px;
            }}
            .org-employee-meta span {{
                display: inline-flex;
                align-items: center;
                border-radius: 999px;
                padding: 4px 8px;
                font-size: 12px;
                font-weight: 700;
                color: #334155;
                background: #e2e8f0;
            }}
            .org-empty {{
                padding: 16px 0 8px;
                color: #475569;
                font-size: 14px;
            }}
            /* ---- 본부 아코디언 ---- */
            .org-hq-list {{
                display: flex;
                flex-direction: column;
                gap: 16px;
                margin-top: 18px;
            }}
            .org-hq {{
                border: 1px solid #dbe7f3;
                border-radius: 20px;
                background: linear-gradient(135deg, #ffffff 0%, #f6faff 100%);
                box-shadow: 0 8px 24px rgba(15, 23, 42, 0.05);
                overflow: hidden;
            }}
            .org-hq-summary {{
                list-style: none;
                cursor: pointer;
                display: flex;
                align-items: center;
                gap: 12px;
                padding: 16px 20px;
                font-weight: 800;
                color: #0f172a;
                background: linear-gradient(135deg, #eef6ff 0%, #e0ecfb 100%);
                transition: background 0.25s ease;
                user-select: none;
            }}
            .org-hq-summary::-webkit-details-marker {{ display: none; }}
            .org-hq-summary:hover {{ background: #e0ecfb; }}
            .org-hq-name {{ font-size: 20px; }}
            .org-hq-count {{
                font-size: 12px;
                font-weight: 700;
                color: #1d4ed8;
                background: rgba(255, 255, 255, 0.85);
                border: 1px solid #cfe0f5;
                border-radius: 999px;
                padding: 4px 10px;
                white-space: nowrap;
            }}
            .org-hq-caret {{
                margin-left: auto;
                font-size: 16px;
                color: #2563eb;
                transition: transform 0.3s ease;
            }}
            .org-hq[open] .org-hq-caret {{ transform: rotate(180deg); }}
            .org-hq[open] .org-grid {{ animation: orgFade 0.35s ease; }}
            @keyframes orgFade {{
                from {{ opacity: 0; transform: translateY(-6px); }}
                to   {{ opacity: 1; transform: translateY(0); }}
            }}
            .org-hq .org-grid {{ padding: 16px 20px 20px; margin-top: 0; }}
            .org-dept {{ transition: transform 0.2s ease, box-shadow 0.2s ease; }}
            .org-dept:hover {{
                transform: translateY(-3px);
                box-shadow: 0 14px 30px rgba(15, 23, 42, 0.10);
            }}
            .org-employee {{ transition: transform 0.18s ease, border-color 0.18s ease; }}
            .org-employee:hover {{ transform: translateX(3px); border-color: #93c5fd; }}
            /* ---- 세트 연계 칩 (자격증 → 업무기준) ---- */
            .org-employee-set {{
                display: flex;
                gap: 6px;
                flex-wrap: wrap;
                margin-top: 8px;
            }}
            .org-chip {{
                font-size: 11px;
                font-weight: 800;
                border-radius: 999px;
                padding: 3px 9px;
            }}
            .chip-cert {{ color: #065f46; background: #d1fae5; }}
            .chip-work {{ color: #92400e; background: #fef3c7; }}
            .chip-none {{ color: #64748b; background: #eef2f7; }}
            .org-employee-certs {{
                margin-top: 6px;
                font-size: 11px;
                color: #64748b;
                line-height: 1.4;
                overflow: hidden;
                text-overflow: ellipsis;
                display: -webkit-box;
                -webkit-line-clamp: 2;
                -webkit-box-orient: vertical;
            }}
            /* ---- 반응형 / 모바일 ---- */
            @media (max-width: 640px) {{
                .org-title {{ font-size: 22px; }}
                .org-summary {{ padding: 16px; border-radius: 16px; }}
                .org-grid {{ grid-template-columns: 1fr; gap: 12px; }}
                .org-hq .org-grid {{ padding: 12px; }}
                .org-hq-summary {{ padding: 14px 16px; gap: 8px; flex-wrap: wrap; }}
                .org-hq-name {{ font-size: 17px; }}
                .org-root {{ width: auto; }}
            }}
            @media (prefers-reduced-motion: reduce) {{
                .org-hq[open] .org-grid,
                .org-dept, .org-employee, .org-hq-caret, .org-hq-summary {{
                    animation: none;
                    transition: none;
                }}
            }}
        </style>
        <div class="org-wrap">
            <div class="org-summary">
                <div class="org-kicker">자동 갱신</div>
                <div class="org-title">전문가 조직도</div>
                <div class="org-desc">3대 본부(원가·건설·학술) 기준으로 묶고, 직급순(상위→하위)으로 내려옵니다. 각 인원은 보유 자격증 → 연관 업무기준으로 연계됩니다. 본부 제목을 눌러 펼치고 접을 수 있습니다.</div>
                <div class="org-stats">
                    <span class="org-stat">본부 {hq_count}개</span>
                    <span class="org-stat">부서 {dept_count}개</span>
                    <span class="org-stat">직원 {employee_count}명</span>
                    <span class="org-stat">자격 연계 {certified}명</span>
                    <span class="org-stat">정렬: 본부 → 직급(↓) → 이름</span>
                </div>
            </div>
            <div class="org-rail">
                <div class="org-root">
                    <div class="org-root-title">연구소 (원장 직속)</div>
                    <div class="org-root-sub">전문가 인력 → 자격증 → 실적 → 업무기준 세트 연계</div>
                </div>
            </div>
            <div class="org-hq-list">{''.join(hq_blocks)}</div>
        </div>
        """
        components.html(html, height=min(2400, 360 + employee_count * 96), scrolling=True)
