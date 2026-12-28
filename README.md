# 먹통주의보

해외에 나가면 카카오톡, 유튜브, 구글 지도가 안 열리는 곳이 있습니다. 먹통주의보는 떠나기 전날 밤에 여는 앱입니다. 나라를 고르고 꼭 써야 할 앱을 누르면, 현지에서 열리는지 알려 주고 오늘 할 일을 순서대로 보여 줍니다.

써 보기: https://meoktong.pages.dev/

## 하는 일
1. 측정 지점이 있는 나라 전부(120곳 남짓)의 통신사 인터넷에서 앱 24개의 대표 주소를 눌러 봅니다. 한 시간에 한 번, 오래된 나라부터 돌아가며 잽니다.
2. GenRank.com에서 AI가 메신저, 여행 지도, 통역 앱으로 무엇을 추천하는지 읽고, 그 나라에서 열리는 것만 남겨 대신할 앱을 고릅니다.
3. 홈 화면 캡처를 넣으면 깔린 앱을 알아서 찾습니다(`scan.js`). 그림은 브라우저 안에서만 읽고 어디에도 보내지 않습니다. 폴더 안의 앱과 색을 바꾼 아이콘은 못 찾습니다.
4. 로밍 신청 전화, 앱 깔기, 가족에게 보낼 문자까지 단추로 잇습니다.

## 실행
파이썬 3.11 이상이면 됩니다. 따로 깔 것은 없습니다.

```
python measure.py                지금 한도만큼 오래된 나라부터 재기
python measure.py CN,RU --wait   이 나라들을 꼭 재기
python fetch_genrank.py          AI 추천 다시 읽기(한 주에 한 번, 환경 변수 GENRANK_API_KEY)
python build.py                  dist/ 에 화면 굽기
python -m http.server -d dist    화면 열기
```

## 자료
- 현지 접속: [Globalping](https://globalping.io) 공개 API `POST /v1/measurements`, `GET /v1/measurements/{id}`, `GET /v1/limits`
- 막힌 사실 보충: [Windscribe CensorMap](https://windscribe.com/censormap) 나라별 페이지. 우리가 못 잰 나라와 앱 통화 제한을 `data/reports.json`에 출처와 함께 적습니다
- 지구 사진: [NASA GIBS](https://www.earthdata.nasa.gov/engage/open-data-services-software/earthdata-developer-portal/gibs-api) Blue Marble
- 나라 위치: [mledoze/countries](https://github.com/mledoze/countries) (ODbL)
- 앱 로고: 앱스토어에 올라온 그림(`python fetch_logos.py`). 어느 앱인지 알아보게 하려고 썼고, 상표는 각 회사의 것입니다. 이 저장소의 사용 허락에 로고는 들어가지 않습니다
- 국기: [circle-flags](https://github.com/HatScripts/circle-flags) (MIT)
- AI 추천: GenRank.com API `GET /api/v2/runs`, `GET /api/v2/questions/{slug}/results`. 최근 네 주 답변을 읽어 앱마다 추천한 답변 수만 `data/genrank.json`에 저장합니다
  - [외국 친구랑 연락할 때 많이 쓰는 메신저는?](https://www.genrank.com/ko-kr/q/social-messaging-best-general)
  - [해외여행 가서 쓰기 좋은 지도 앱은?](https://www.genrank.com/ko-kr/q/lifestyle-navigation-best-general-3)
  - [해외여행 갈 때 쓰기 좋은 통역 앱 추천해 줘](https://www.genrank.com/ko-kr/q/lifestyle-translation-best-general)

## 오류가 나면
- 화면은 미리 구운 파일이라 열 때 다른 서버를 기다리지 않습니다.
- 재기에 실패하면 반쪽 기록을 쌓지 않고, 지난 기록을 잰 시각과 함께 그대로 보여 줍니다.
- 확인하지 못한 앱은 화면에 「확인 필요」으로 나옵니다.

## 못 하는 것
- 주소에 닿아도 서비스가 그 나라를 거절하면(HTTP 403, 451) 안 열림으로 적습니다. 홍콩의 챗GPT가 그렇습니다.
- 대표 주소가 열리는지만 잽니다. 앱 안의 통화나 결제가 되는지는 모릅니다.
- 회사 서버용 인터넷으로 재면 막힌 나라도 열린다고 나올 수 있어, 통신사 지점을 먼저 씁니다.
- 앱이 하나도 안 열린 나라는 재는 지점이 고장 난 것으로 보고 「재는 중」에 둡니다. 두 번밖에 못 재 본 앱은 안 열려도 「확인 필요」로 적습니다.
- 어느 나라에서도 안 열린 앱은 「막힘」이 아니라 「확인 필요」으로 적습니다.
- VPN은 안내하지 않습니다.
