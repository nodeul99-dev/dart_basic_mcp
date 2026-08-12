# dart_basic_mcp

DART(금융감독원 전자공시시스템) Open API를 Claude에서 바로 사용할 수 있게 해주는 MCP 서버입니다.

## 제공 기능

| 도구 | 설명 |
|---|---|
| `search_company` | 기업명(부분 일치)으로 corp_code 검색 |
| `get_company_info` | corp_code로 기업 기본 정보 조회 |
| `list_disclosures` | 공시 목록 조회 (기간·유형 필터 지원) |
| `get_financial_statement` | 단일기업 재무제표 조회 (연간/분기) |
| `get_multi_financial_statement` | 다중기업 재무제표 일괄 조회 |
| `get_major_shareholder` | 최대주주 현황 조회 |
| `get_executive_info` | 임원 현황 조회 |
| `get_employee_info` | 직원 현황 조회 |
| `get_dividend_info` | 배당 사항 조회 |
| `get_capital_increase` | 증자·감자 현황 조회 |

## 설치 방법

### 1. 패키지 설치

```bash
pip install fastmcp httpx
```

### 2. DART API 키 발급

[DART Open API](https://opendart.fss.or.kr) 에서 회원가입 후 API 키를 발급받으세요.

### 3. Claude Desktop 설정

`claude_desktop_config.json` 에 아래 내용을 추가합니다.

- **Windows**: `%APPDATA%\Claude\claude_desktop_config.json`
- **macOS**: `~/Library/Application Support/Claude/claude_desktop_config.json`

```json
{
  "mcpServers": {
    "dart-mcp": {
      "command": "python",
      "args": ["/path/to/dart_mcp.py"],
      "env": {
        "DART_API_KEY": "여기에_API_키_입력"
      }
    }
  }
}
```

> Windows 경로는 JSON 이스케이프 규칙 때문에 역슬래시를 두 번 써야 합니다.
> 예: `"C:\\Users\\사용자명\\dart_basic_mcp\\dart_mcp.py"`

### 4. Claude Desktop 재시작

설정 저장 후 Claude Desktop을 재시작하면 바로 사용할 수 있습니다.
창만 닫으면 트레이에 남아 설정을 다시 읽지 않으므로, 트레이 아이콘에서 완전히 종료 후 실행하세요.

## 사내망 등 TLS 인증서 문제가 있는 환경

기본적으로 TLS 인증서를 정상 검증합니다. 트래픽을 가로채는 프록시가 자체 서명 인증서를
사용하는 환경에서 `SSLCertVerificationError` 가 발생하면, 해당 CA 번들 경로를
`DART_CA_BUNDLE` 환경변수로 지정하세요.

```json
"env": {
  "DART_API_KEY": "여기에_API_키_입력",
  "DART_CA_BUNDLE": "C:\\path\\to\\corp-ca-bundle.pem"
}
```

인증서 검증을 끄는 방식은 중간자 공격에 API 키가 그대로 노출되므로 사용하지 않습니다.

## 사용 예시

Claude 채팅창에서 자연어로 질문하면 됩니다.

```
삼성전자 corp_code 알려줘
NI스틸 2025년 재무상태표 보여줘
카카오 최근 공시 목록 조회해줘
현대차 2024년 연결 재무제표 보여줘
```

## 참고

- DART Open API 공식 문서: https://opendart.fss.or.kr/guide/main.do
- 재무제표 `reprt_code`: `11011`=사업보고서, `11012`=반기, `11013`=1분기, `11014`=3분기
- `fs_div`: `CFS`=연결재무제표, `OFS`=별도재무제표
