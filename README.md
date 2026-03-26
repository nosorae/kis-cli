# kis-cli

한국투자증권(KIS) Open Trading API를 위한 Python CLI 래퍼입니다.

실시간 시세 조회, 국내/해외 주식 주문, WebSocket 스트림을 터미널에서 직접 실행할 수 있습니다.
**모의투자는 지원하지 않으며, 실거래 전용입니다.**

## 면책 조항 (Disclaimer)

> **이 소프트웨어는 "있는 그대로(AS-IS)" 제공됩니다.**
> 이 도구를 사용한 매매로 발생하는 모든 손실은 전적으로 사용자의 책임입니다.
> 개발자는 이 도구의 사용으로 인한 직접적, 간접적 손해에 대해 어떠한 법적 책임도 지지 않습니다.
> 반드시 소액으로 충분한 테스트를 거친 후 사용하시기 바랍니다.

## 기반 API

[한국투자증권 Open API](https://apiportal.koreainvestment.com/) (KIS Developers)를 기반으로 합니다.

- 인증: OAuth2 (앱 키/시크릿 기반 접근토큰 발급)
- 국내 주식: REST API (시세, 호가, 잔고, 주문)
- 해외 주식: REST API (시세, 잔고, 주문)
- 실시간: WebSocket (체결가, 호가, 체결통보)
- 공식 API 문서: https://apiportal.koreainvestment.com/apiservice

## 주요 기능

| 커맨드 | 설명 |
|--------|------|
| `kis auth` | OAuth2 토큰 발급 및 관리 |
| `kis time` | KST/EST 시각, 국내/해외 장 상태 조회 |
| `kis kr price\|bars\|orderbook` | 국내 주식 시세/분봉/호가 |
| `kis kr balance\|orders` | 국내 잔고/주문내역 |
| `kis kr buy\|sell\|cancel` | 국내 주식 매수/매도/취소 |
| `kis us price\|bars` | 해외 주식 시세/분봉 |
| `kis us balance\|orders` | 해외 잔고/주문내역 |
| `kis us buy\|sell\|cancel` | 해외 주식 매수/매도/취소 |
| `kis stream kr trade\|orderbook\|fills` | 국내 실시간 스트림 |
| `kis stream us trade\|fills` | 해외 실시간 스트림 |

모든 커맨드에 `--format json` 옵션을 지원하여 자동화 파이프라인에 바로 연결할 수 있습니다.

## 설치

```bash
# pip
pip install git+https://github.com/nosorae/kis-cli.git

# 또는 로컬 개발용 (editable)
git clone https://github.com/nosorae/kis-cli.git
cd kis-cli
pip install -e ".[dev]"
```

## 설정

`.env.example`을 복사하여 `.env`를 생성하고 한국투자증권에서 발급받은 키를 입력합니다.

```bash
cp .env.example .env
```

```env
KIS_APP_KEY=<앱 키>
KIS_APP_SECRET=<앱 시크릿>
KIS_ACCOUNT_NO=12345678-01
KIS_HTS_ID=<고객(HTS) ID>   # kis stream kr fills / us fills 사용 시 필요
```

API 키는 [KIS Developers](https://apiportal.koreainvestment.com/)에서 실전투자 계정으로 발급받을 수 있습니다.

`KIS_HTS_ID`는 Open API 앱 키와 다른 값입니다. 한국투자증권 웹/HTS 로그인에 쓰는 고객(HTS) ID이며,
실시간 체결통보 WebSocket이 이 값을 구독 키로 사용합니다. 시세 조회, 잔고 조회, 일반 주문 조회만 쓸 때는 없어도 되지만
`kis stream kr fills`, `kis stream us fills`를 쓰려면 반드시 설정해야 합니다.

## 사용 예시

```bash
# 토큰 발급 확인
kis auth

# 삼성전자 현재가
kis kr price 005930

# AAPL 5분봉 20개
kis us bars AAPL --interval 5 --count 20 --format json

# 국내 잔고 조회
kis kr balance --format json

# 삼성전자 시장가 10주 매수
kis kr buy 005930 --qty 10 --confirm

# 삼성전자 실시간 체결 스트림 (10건 후 종료)
kis stream kr trade 005930 --events 10 --format json

# 국내 주문/체결 통보 스트림 (고객 HTS ID 필요)
kis stream kr fills --events 1 --timeout 10 --format json
```

## 요구 사항

- Python 3.11+
- 한국투자증권 실전투자 계정 및 Open API 키

## 라이선스

MIT
