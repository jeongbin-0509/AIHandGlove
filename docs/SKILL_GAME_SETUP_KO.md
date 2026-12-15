# 새 장갑 대전 게임 — 데이터 수집 준비

작성일: 2026-12-15

## 이번에 준비한 범위

- 새 수집 테이블 이름: `public.skill_samples`
- 허용 동작: `올리기`, `내리기`, `찌르기`, `배기`
- `배기`는 사용자가 요청한 표기를 그대로 사용한다. `베기`는 다른 라벨로 간주하여 거부한다.
- 기존 수어 테이블 `glove_samples`와 기존 학습 모델은 유지한다.
- 새 테이블에는 가짜 센서 샘플을 넣지 않는다. 네 종류는 label 제약으로 정의되며 실제 수집 전에는 행이 0개다.
- 기존 방식대로 20Hz, 40프레임, 프레임당 11채널, 저장 여부 확인, 비동기 업로드를 사용한다.
- 새 동작 화면과 기존 수어 화면은 localStorage 업로드 대기열도 분리한다.

## 현재 적용 상태

사용자가 SQL Editor에서 실행한 뒤 원격 `public.skill_samples` 테이블 생성이 확인되었다. 기존 `glove_samples`도 그대로 존재한다. 네 동작의 실제 DB 조회 결과는 각각 0개이다.

로컬 수집 서버 코드를 실제 Supabase에 연결해 `/api/skills/labels`와 `/api/skills/sample-counts`를 호출했고 모두 HTTP 200을 반환했다. 테스트용 센서 샘플은 원격 DB에 추가하지 않았다.

운영 수집 사이트 `https://ai-hand-glove-collector.onrender.com`은 HTTP 503과 “Service Suspended — This service has been suspended by its owner.”를 반환한다. Render에서 서비스를 재개하고 변경 코드를 배포해야 새 웹 수집 화면을 사용할 수 있다. DB 준비는 완료됐으며 운영 사이트 반영은 남아 있다.

## 1. Supabase에서 테이블 생성

기존 프로젝트 대시보드:
https://supabase.com/dashboard/project/rvqzujrbntxdrodosxxg

프로젝트가 사용 가능한 상태인지 확인한 뒤 SQL Editor에서 아래 파일 내용을 실행한다.

`supabase/migrations/20261215_skill_samples.sql`

SQL은 기존 수어 테이블을 수정하지 않는다. 새 테이블, 수집 상태별 인덱스, RLS와 서버용 접근 권한을 설정한다. 브라우저의 anon/authenticated 역할에는 직접 접근을 허용하지 않는다.

생성 후 확인 SQL:

```sql
select table_name
from information_schema.tables
where table_schema = 'public' and table_name = 'skill_samples';

with labels(label, position) as (
  values ('올리기', 1), ('내리기', 2), ('찌르기', 3), ('배기', 4)
)
select labels.label, count(samples.id) as sample_count
from labels
left join public.skill_samples samples on samples.label = labels.label
group by labels.label, labels.position
order by labels.position;
```

첫 수집 전에는 네 종류 모두 0개로 표시되는 것이 정상이다.

## 2. 수집 웹 서버에 코드 반영

변경 파일:

- `web/app.py`: 새 동작용 API와 화면 경로
- `web/public/app.js`: 수집 모드별 API·대기열 분리, raw_ 센서 필드 지원
- `web/public/index.html`: 기존 수어/새 스킬 수집 전환 링크

기존 수집 서버에 변경 코드를 배포한 뒤 관리자 로그인 후 **새 스킬 동작 수집**을 선택한다.

- 새 수집 화면: 기존 수집 사이트 주소 뒤에 `/collect/skills`
- 기존 수어 수집: `/collect`

현재 로컬 게임 서버인 `jetson/local_display.py`의 5000/5001 포트에 수집 API를 새로 추가한 것은 아니다. 수집 화면은 기존 `web/app.py` 서버에 속한다. 원격 서버 배포 전에는 운영 사이트에 이 경로가 나타나지 않는다.

## API

| 경로 | 역할 |
|---|---|
| GET `/api/skills/labels` | 네 동작 목록 |
| GET `/api/skills/sample-counts` | 새 테이블의 동작별 개수 |
| POST `/api/skills/samples` | 관리자 로그인 후 샘플 저장 |
| GET `/api/skills/training-data` | 기존 Jetson 인증 방식으로 approved 샘플 조회 |

새 샘플은 pending으로 저장한다. 승인·반려 기준은 기존 방식과 같다. 승인 데이터 조회 API는 approved만 반환한다.

센서 배열은 40×11이어야 하며 NaN, 무한대, 문자열, 불리언 등 잘못된 값은 저장 요청에서 거부한다. 새 API는 기존 수어·none·정의하지 않은 동작을 거부한다. 요청 본문에서 임의의 테이블을 지정할 수 없다.

## 다음 단계의 게임 방향

사용자가 설명한 규칙:

1. 두 사람이 각각 장갑을 착용한다.
2. 라운드 시작 시 각자 서로 다른 목표 동작을 제시한다.
3. 자기 목표 동작을 먼저 완성한 사람이 스킬을 발동해 상대에게 피해를 준다.
4. 다음 라운드로 넘어간다.

아직 정하지 않은 항목: 실제 손 모양, 스킬별 피해량, 체력, 동시 인식 처리 기준, 라운드 제한 시간, 게임 종료 조건.

이번 변경은 수집 준비 단계다. 기존 점수제 게임을 체력 대전 게임으로 교체하거나 새 모델을 학습한 상태는 아니다.

## AI 재사용 시 고려할 점

현재 motion TCN 구조를 새 데이터에 맞춰 재학습하는 방향은 가능하다. 기존 수어 가중치 그대로 새 동작을 인식할 수 있다는 뜻은 아니다. 기존 학습 스크립트는 수어 6개 클래스가 고정되어 있으므로, 새 데이터 학습 단계에서 라벨·클래스 수·평가 코드를 수정해야 한다.

손을 올리고 내리고 찌르고 휘두르는 동작이라면 자이로 변화량 중심 설계를 검토할 수 있다. 손을 움직이지 않고 손가락 모양만 구분할 경우 현재의 작은 플렉스 비중과 상대 변화 전처리가 불리할 수 있어 정적인 손가락 값도 활용하도록 비교해야 한다. 손 모양이 정해지기 전에는 모델 구조를 확정하지 않는다.

현재는 요청한 네 종류만 만든다. 동작 사이의 대기 상태를 처리하는 방법은 실제 게임 구현과 데이터 확인 후 별도로 결정한다.

## 로컬 검증 명령

```bash
.venv/bin/python -m unittest discover -s tests -p test_skill_collection.py
node --check web/public/app.js
```

테스트는 모의 DB를 사용하므로 Supabase에 테스트 데이터가 저장되지 않는다.
