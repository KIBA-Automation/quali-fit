# ============================================================
# UI label translations (identifiers stay English, display 한글)
# ============================================================
MODE_LABELS = {
    "manage":    "데이터 관리",
    "recommend": "직원 추천",
}

TABLE_LABELS = {
    "employee":            "직원 기본정보",
    "education":           "학력",
    "employee_cert":       "자격증 보유",
    "cert_master":         "자격증 마스터",
    "work_code_master":    "업무분류 마스터",
    "work_code_cert_map":  "업무분류-자격증 매핑",
}

CATEGORIES = {
    "employee_group": ["employee", "education", "employee_cert"],
    "work_group":     ["work_code_master", "work_code_cert_map"],
    "cert_group":     ["cert_master"],
}
CATEGORY_LABELS = {
    "employee_group": "직원",
    "work_group":     "업무분류",
    "cert_group":     "한국 자격증 목록",
}

COLUMN_LABELS = {
    # employee
    "employee_id":         "직원번호",
    "name":                "이름",
    "dept":                "부서",
    "title":               "직책",
    # cert_master
    "cert_code":           "자격증코드",
    "cert_name":           "자격증명",
    "l1_category":         "대분류",
    "l2_category":         "중분류",
    "costing_use":         "원가산정활용",
    "description":         "자격증내용",
    "performable_work":    "수행가능업무",
    "influence":           "영향력",
    "license_type":        "자격유형",
    "evidence_type":       "증빙유형",
    "license_grade":       "자격등급",
    "keywords":            "키워드",
    "ministry":            "관련부처",
    "issuer":              "발급기관",
    # work_code_master
    "work_code":           "업무분류코드",
    "l1":                  "대분류",
    "l2":                  "중분류",
    "l3":                  "소분류",
    "task_type":           "업무구분",
    "classification_basis":"분류기준",
    "applied_keywords":    "적용키워드",
    "classification_note": "분류근거",
    "guidelines":          "관련지침",
    "related_laws":        "관련법령",
    "owner":               "책임자",
    # education
    "education_id":        "학력번호",
    "keco_major":          "고용직업분류 대분류",
    "keco_minor":          "고용직업분류 중분류",
    "level":               "학력수준",
    "degree":              "학위",
    "school":              "학교명",
    "faculty":             "학부",
    "major":               "전공",
    "note":                "비고",
    # employee_cert
    "acquired_at":         "취득일",
    "registered_at":       "등록일",
    "expires_at":          "유효기간",
    # scoring outputs
    "score":               "점수",
    "match_count":         "매칭수",
    "expired_count":       "만료수",
    "valid":               "유효",
    "contribution":        "기여도",
}


def _label(col: str) -> str:
    return COLUMN_LABELS.get(col, col)
