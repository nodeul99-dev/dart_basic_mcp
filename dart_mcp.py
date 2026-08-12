import io
import os
import zipfile
import xml.etree.ElementTree as ET

import httpx
from fastmcp import FastMCP

DART_API_KEY = os.environ.get("DART_API_KEY", "")
BASE_URL = "https://opendart.fss.or.kr/api"

# TLS 인증서 검증 설정 — 기본값은 검증 활성화.
# 사내망처럼 트래픽을 가로채는 프록시가 자체 서명 인증서를 쓰는 환경에서는
# DART_CA_BUNDLE 에 해당 CA 번들(.pem) 경로를 지정한다.
# 검증을 끄면 중간자 공격에 API 키가 노출되므로 검증 비활성화는 사용하지 않는다.
VERIFY: str | bool = os.environ.get("DART_CA_BUNDLE", "") or True

mcp = FastMCP("dart-mcp")

_corp_list: list[dict] | None = None


async def _load_corp_list() -> list[dict]:
    global _corp_list
    if _corp_list is not None:
        return _corp_list
    async with httpx.AsyncClient(timeout=60, verify=VERIFY) as client:
        r = await client.get(
            f"{BASE_URL}/corpCode.xml",
            params={"crtfc_key": DART_API_KEY},
        )
        r.raise_for_status()
    with zipfile.ZipFile(io.BytesIO(r.content)) as z:
        xml_data = z.read(z.namelist()[0])
    root = ET.fromstring(xml_data)
    _corp_list = [
        {
            "corp_code": item.findtext("corp_code", ""),
            "corp_name": item.findtext("corp_name", ""),
            "stock_code": item.findtext("stock_code", ""),
            "modify_date": item.findtext("modify_date", ""),
        }
        for item in root.findall("list")
    ]
    return _corp_list


async def dart_get(endpoint: str, params: dict) -> dict:
    params["crtfc_key"] = DART_API_KEY
    async with httpx.AsyncClient(timeout=30, verify=VERIFY) as client:
        r = await client.get(f"{BASE_URL}/{endpoint}", params=params)
        r.raise_for_status()
        return r.json()


@mcp.tool()
async def search_company(corp_name: str) -> list[dict]:
    """기업명(부분 일치)으로 DART 기업 검색 — corp_code 포함한 목록 반환"""
    corps = await _load_corp_list()
    keyword = corp_name.strip().lower()
    results = [c for c in corps if keyword in c["corp_name"].lower()]
    return results[:20]


@mcp.tool()
async def get_company_info(corp_code: str) -> dict:
    """corp_code로 기업 기본 정보 조회"""
    return await dart_get("company.json", {"corp_code": corp_code})


@mcp.tool()
async def list_disclosures(
    corp_code: str = "",
    bgn_de: str = "",
    end_de: str = "",
    pblntf_ty: str = "",
    page_no: int = 1,
    page_count: int = 10,
) -> dict:
    """공시 목록 조회
    - corp_code: 기업 고유번호 (선택)
    - bgn_de: 시작일 YYYYMMDD
    - end_de: 종료일 YYYYMMDD
    - pblntf_ty: 공시유형 (A:정기, B:주요사항, C:발행공시, D:지분공시, E:기타, F:외부감사, G:펀드, H:자산유동화, I:거래소, J:공정위)
    """
    params: dict = {"page_no": page_no, "page_count": page_count}
    if corp_code:
        params["corp_code"] = corp_code
    if bgn_de:
        params["bgn_de"] = bgn_de
    if end_de:
        params["end_de"] = end_de
    if pblntf_ty:
        params["pblntf_ty"] = pblntf_ty
    return await dart_get("list.json", params)


@mcp.tool()
async def get_financial_statement(
    corp_code: str,
    bsns_year: str,
    reprt_code: str = "11011",
    fs_div: str = "CFS",
) -> dict:
    """단일기업 재무제표 조회
    - corp_code: 기업 고유번호
    - bsns_year: 사업연도 (예: 2023)
    - reprt_code: 11013=1Q, 11012=반기, 11014=3Q, 11011=사업보고서
    - fs_div: CFS=연결, OFS=별도
    """
    return await dart_get(
        "fnlttSinglAcnt.json",
        {
            "corp_code": corp_code,
            "bsns_year": bsns_year,
            "reprt_code": reprt_code,
            "fs_div": fs_div,
        },
    )


@mcp.tool()
async def get_financial_statement_all(
    corp_code: str,
    bsns_year: str,
    reprt_code: str = "11011",
    fs_div: str = "CFS",
) -> dict:
    """단일기업 전체 재무제표 조회 (감사보고서 포함 전체 계정과목)
    - corp_code: 기업 고유번호
    - bsns_year: 사업연도 (예: 2023)
    - reprt_code: 11013=1Q, 11012=반기, 11014=3Q, 11011=사업보고서
    - fs_div: CFS=연결, OFS=별도
    비상장 외부감사 법인 등 감사보고서만 제출하는 기업의 재무제표 조회 시 사용
    """
    return await dart_get(
        "fnlttSinglAcntAll.json",
        {
            "corp_code": corp_code,
            "bsns_year": bsns_year,
            "reprt_code": reprt_code,
            "fs_div": fs_div,
        },
    )


@mcp.tool()
async def get_disclosure_document(rcept_no: str) -> dict:
    """공시 원문 문서 ZIP 다운로드 후 파일 목록 반환
    - rcept_no: 접수번호 (list_disclosures 결과의 rcept_no)
    반환: ZIP 내 파일명, 크기 목록. 실제 엔드포인트는 /api/document.xml (ZIP 반환)
    """
    async with httpx.AsyncClient(timeout=60, verify=VERIFY) as client:
        r = await client.get(
            f"{BASE_URL}/document.xml",
            params={"crtfc_key": DART_API_KEY, "rcept_no": rcept_no},
        )
        r.raise_for_status()
    content_type = r.headers.get("content-type", "")
    if "json" in content_type or "xml" in content_type.lower():
        # Error response (not a ZIP)
        try:
            return r.json()
        except Exception:
            return {"status": "error", "message": r.text[:500]}
    try:
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            files = [
                {
                    "filename": info.filename,
                    "file_size": info.file_size,
                    "compress_size": info.compress_size,
                }
                for info in z.infolist()
            ]
        return {"status": "000", "message": "정상", "total_files": len(files), "list": files}
    except zipfile.BadZipFile:
        return {"status": "error", "message": "응답이 ZIP 형식이 아닙니다"}


@mcp.tool()
async def get_multi_financial_statement(
    corp_code: str,
    bsns_year: str,
    reprt_code: str = "11011",
    fs_div: str = "CFS",
) -> dict:
    """다중기업 재무제표 조회 (최대 100개)
    corp_code는 쉼표로 구분된 기업 고유번호 목록
    """
    return await dart_get(
        "fnlttMultiAcnt.json",
        {
            "corp_code": corp_code,
            "bsns_year": bsns_year,
            "reprt_code": reprt_code,
            "fs_div": fs_div,
        },
    )


@mcp.tool()
async def get_major_shareholder(corp_code: str) -> dict:
    """최대주주 현황 조회"""
    return await dart_get("hyslrSttus.json", {"corp_code": corp_code})


@mcp.tool()
async def get_executive_info(corp_code: str) -> dict:
    """임원 현황 조회"""
    return await dart_get("exctvSttus.json", {"corp_code": corp_code})


@mcp.tool()
async def get_employee_info(corp_code: str) -> dict:
    """직원 현황 조회"""
    return await dart_get("empSttus.json", {"corp_code": corp_code})


@mcp.tool()
async def get_dividend_info(corp_code: str) -> dict:
    """배당에 관한 사항 조회"""
    return await dart_get("alotMatter.json", {"corp_code": corp_code})


@mcp.tool()
async def get_capital_increase(corp_code: str) -> dict:
    """증자(감자) 현황 조회"""
    return await dart_get("irdsSttus.json", {"corp_code": corp_code})


if __name__ == "__main__":
    mcp.run(transport="stdio")
