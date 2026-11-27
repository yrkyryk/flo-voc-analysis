"""VOC taxonomy for music streaming app reviews.

Categories were derived from reading ~130 low-rating reviews across FLO, Melon and Spotify.
"""

from __future__ import annotations

from typing import Final

# code -> (Korean label, definition used in the prompt)
CATEGORIES: Final[dict[str, tuple[str, str]]] = {
    "billing": ("결제·환불·해지", "결제 오류, 원치 않은 자동결제, 환불 요청, 해지 어려움, 요금·프로모션 조건 불만"),
    "ads": ("광고", "광고 빈도·길이, 유료인데 광고가 나옴"),
    "playback": ("재생·접속 오류", "재생 끊김, 앱 실행 불가, 접속 지연, 강제 종료, 다운로드 실패, 버그"),
    "account": ("로그인·계정·데이터", "로그인 불가, 계정 연동, 재생목록·좋아요 등 사용자 데이터 유실"),
    "recommendation": ("추천·자동재생", "추천 품질, 다음곡 자동재생·알고리즘, 의도치 않은 곡 재생"),
    "library": ("재생목록·보관함", "플레이리스트 편집, 재생 순서, 보관함 관리·검색 불편"),
    "catalog": ("음원·콘텐츠", "원하는 곡 없음, 미리듣기만 가능, 가사 오류·싱크, 음질"),
    "feature_ui": ("기능·UI", "UI 불편, 위젯, 기능 요청(배속, 검색 등), 업데이트 후 화면 변화"),
    "device": ("기기·외부 연동", "안드로이드 오토, 차량, 워치, PC, TV·스피커 등 외부 기기 연동"),
    "support": ("고객센터·운영", "고객센터 응대, 문의 무응답, 운영 정책·공정성 불만"),
    "praise": ("만족·칭찬", "뚜렷한 불만 없이 만족·칭찬만 있는 리뷰"),
    "other": ("기타", "위 어디에도 해당하지 않거나 의미를 알 수 없는 리뷰"),
}

SENTIMENTS: Final[tuple[str, ...]] = ("positive", "neutral", "negative")

# high: money lost or the app is unusable; medium: clear friction; low: suggestions/praise
URGENCIES: Final[tuple[str, ...]] = ("high", "medium", "low")

CATEGORY_CODES: Final[tuple[str, ...]] = tuple(CATEGORIES)
