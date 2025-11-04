# Thyroid
갑상선 서비스 [react/django/flask]



# Thyroid Disease Prediction System

갑상선 질환 진단을 위한 풀스택 웹 애플리케이션입니다.

## 프로젝트 구성

```
Thyroid/
├── Thyroid_Frontend/     # React + Vite (Port 5173)
├── Thyroid_Backend/      # Django REST API (Port 8000)
└── ml_server/            # Flask ML Server (Port 9000)
```

## 기술 스택

| 레이어 | 기술 |
|--------|------|
| **Frontend** | React 19, Vite, Axios, React Router |
| **Backend** | Django 5.2, DRF 3.16, SimpleJWT 5.5 |
| **ML Server** | Flask 3.0, Scikit-learn 1.7, Pandas, NumPy |
| **Database** | MySQL (Cloud SQL) |
| **ML Model** | SVM with RBF kernel |

## 시스템 아키텍처

```
[React Frontend (Vite)]
        ↓ HTTP (Axios + JWT)
[Django Backend (DRF)]
        ↓ HTTP Proxy (requests)
[Flask ML Server]
        ↓
[MySQL Database]
```

### 데이터 흐름

1. **사용자 → React**: 브라우저에서 React 앱 접속
2. **React → Django**: JWT 토큰으로 인증된 API 호출
3. **Django → Flask**: ML 예측 요청 프록시
4. **Flask → Django**: 예측 결과 반환
5. **Django → MySQL**: 환자/예측 데이터 저장
6. **Django → React**: JSON 응답
7. **React → 사용자**: 결과 화면 렌더링

## 주요 기능

### 1. 사용자 인증 및 권한 관리
- JWT 기반 인증 (Access: 4시간, Refresh: 7일)
- 3가지 역할: **일반(general)** / **의사(doctor)** / **관리자(admin)**
- 역할별 접근 제어

### 2. 환자 관리 (의사/관리자 전용)
- 환자 정보 CRUD
- 환자별 예측 이력 조회

### 3. 갑상선 질환 예측
- SVM 모델을 통한 이진 분류 (정상/비정상)
- 입력 특성: TSH, T3, TT4, T4U, FTI (5개)
- 예측 확률 제공
- 의사/관리자는 환자 ID와 연동하여 예측 이력 자동 저장

### 4. 관리자 기능
- 사용자 목록 조회
- 사용자 역할 변경

## 빠른 시작

### 사전 요구사항
- Python 3.11+
- Node.js 18+
- MySQL 8.0+

### 1. MySQL 데이터베이스 설정

```sql
CREATE DATABASE thyroid_db;
CREATE USER 'acorn'@'%' IDENTIFIED BY 'acorn1234';
GRANT ALL PRIVILEGES ON thyroid_db.* TO 'acorn'@'%';
FLUSH PRIVILEGES;
```

### 2. Flask ML 서버 실행

```bash
cd ml_server
pip install -r requirements.txt
python app.py
# 실행: http://0.0.0.0:9000
```

### 3. Django 백엔드 실행

```bash
cd Thyroid_Backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt

# 데이터베이스 마이그레이션
python manage.py migrate

# 슈퍼유저 생성
python manage.py createsuperuser

# 개발 서버 실행
python manage.py runserver
# 실행: http://127.0.0.1:8000
```

### 4. React 프론트엔드 실행

```bash
cd Thyroid_Frontend
npm install
npm run dev
# 실행: http://localhost:5173
```

## API 엔드포인트

### 인증 API (`/api/auth/`)
- `POST /api/auth/register` - 회원가입
- `POST /api/auth/login` - 로그인
- `GET /api/auth/me` - 현재 사용자 정보
- `GET /api/auth/users` - 사용자 목록 (관리자)
- `POST /api/auth/change-role` - 역할 변경 (관리자)

### 환자 API (`/api/patients/`)
- `GET /api/patients/` - 환자 목록
- `POST /api/patients/` - 환자 생성
- `GET /api/patients/{id}` - 환자 상세
- `PUT /api/patients/{id}` - 환자 수정
- `DELETE /api/patients/{id}` - 환자 삭제
- `GET /api/patients/{id}/predictions` - 환자 예측 이력

### ML API (`/api/`)
- `GET /api/schema` - Feature 스키마
- `POST /api/data` - 학습 데이터 조회
- `POST /api/predict` - 갑상선 예측

## 예측 API 사용 예시

```bash
# 1. 로그인하여 JWT 토큰 받기
curl -X POST http://localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username": "doctor1", "password": "pass1234"}'

# 응답: {"access": "eyJ...", "refresh": "eyJ..."}

# 2. 예측 요청
curl -X POST http://localhost:8000/api/predict \
  -H "Authorization: Bearer eyJ..." \
  -H "Content-Type: application/json" \
  -d '{
    "patient_id": 123,
    "rows": [
      {"tsh": 2.5, "t3": 1.8, "tt4": 120, "t4u": 0.95, "fti": 125}
    ]
  }'

# 응답:
# {
#   "pred": [0],
#   "proba": [0.85],
#   "features": ["tsh", "t3", "tt4", "t4u", "fti"],
#   "count": 1,
#   "model_version": "v1"
# }
```

## ML 모델 정보

- **알고리즘**: Support Vector Machine (SVM) with RBF kernel
- **특성(Features)**: 5개
  - `tsh`: 갑상선 자극 호르몬
  - `t3`: 트리요오드티로닌
  - `tt4`: 총 티록신
  - `t4u`: T4 흡수율
  - `fti`: 유리 티록신 지수
- **Target**: Binary (0=normal, 1=abnormal)
- **전처리**: Median Imputation + Standard Scaling
- **하이퍼파라미터**: C=10, gamma='scale'

## 프로젝트 문서

- **[PROJECT_DOCUMENTATION.md](Thyroid_Backend/PROJECT_DOCUMENTATION.md)**: Django 백엔드 상세 문서
- **[SYSTEM_ARCHITECTURE.md](Thyroid_Backend/SYSTEM_ARCHITECTURE.md)**: 전체 시스템 아키텍처 문서

## 디렉토리 구조

### Frontend (React)
```
Thyroid_Frontend/
├── src/
│   ├── api/              # Axios 클라이언트
│   ├── auth/             # 인증 컨텍스트, 보호 라우트
│   ├── components/       # 재사용 컴포넌트
│   ├── pages/            # 페이지 컴포넌트
│   ├── utils/            # 유틸리티
│   ├── App.jsx           # 라우팅
│   └── main.jsx          # 엔트리
├── package.json
└── vite.config.js
```

### Backend (Django)
```
Thyroid_Backend/
├── accounts/             # 사용자 인증/권한
├── patients/             # 환자 관리
├── thyroidapp/           # ML 프록시
├── thyroidsite/          # Django 설정
├── data/                 # 데이터셋
├── media/                # 업로드 파일
└── manage.py
```

### ML Server (Flask)
```
ml_server/
├── models/
│   ├── thyroid_pipeline.joblib  # SVM 모델
│   ├── schema.json              # Feature 스키마
│   └── metrics.json             # 성능 지표
├── app.py                        # Flask 앱
└── requirements.txt
```

## 보안 고려사항

### 개발 환경 설정
현재 설정은 **개발용**이며, **운영 환경에서는 반드시 변경**해야 합니다:

**Django (Thyroid_Backend/thyroidsite/settings.py):**
```python
DEBUG = False  # ⚠️ 운영: False
SECRET_KEY = os.getenv('SECRET_KEY')  # ⚠️ 환경변수 사용
ALLOWED_HOSTS = ["yourdomain.com"]  # ⚠️ 실제 도메인
CORS_ALLOW_ALL_ORIGINS = False  # ⚠️ 운영: False
CORS_ALLOWED_ORIGINS = ["https://yourdomain.com"]
```

**Flask (ml_server/app.py):**
```python
# ⚠️ API Key 설정 (Django와 공유)
export ML_SERVICE_API_KEY="your-secret-key"
```

### 권장 보안 조치
1. **HTTPS 사용** (Let's Encrypt)
2. **환경변수로 시크릿 관리** (.env 파일 + python-decouple)
3. **API Rate Limiting** (django-ratelimit)
4. **SQL Injection 방지** (Django ORM 사용)
5. **XSS 방지** (React는 기본 제공)
6. **CSRF 보호** (Django 기본 제공)

## 트러블슈팅

### 1. Flask 연결 오류
```bash
# Flask 서버 상태 확인
curl http://127.0.0.1:9000/health

# Django 설정 확인
python manage.py shell
>>> from django.conf import settings
>>> settings.ML_SERVICE_URL
```

### 2. CORS 에러
```python
# Django settings.py에 프론트엔드 도메인 추가
CORS_ALLOWED_ORIGINS = [
    "http://localhost:5173",
]
```

### 3. JWT 토큰 만료
```javascript
// React: Refresh Token으로 갱신
const refresh = localStorage.getItem("refresh");
const response = await api.post("/auth/token/refresh/", { refresh });
localStorage.setItem("access", response.data.access);
```

### 4. MySQL 연결 오류
```bash
# PyMySQL 설치 확인
pip install pymysql

# Django 초기화 파일 확인 (Thyroid_Backend/thyroidsite/__init__.py)
import pymysql
pymysql.install_as_MySQLdb()
```

## 테스트

### Backend 테스트
```bash
cd Thyroid_Backend
python manage.py test
```

### Frontend 테스트
```bash
cd Thyroid_Frontend
npm test
```

### ML Server 테스트
```bash
# 헬스체크
curl http://127.0.0.1:9000/health

# 스키마 조회
curl http://127.0.0.1:9000/schema?minimal=1

# 예측 테스트
curl -X POST http://127.0.0.1:9000/predict \
  -H "Content-Type: application/json" \
  -d '{"rows": [{"tsh": 2.5, "t3": 1.8, "tt4": 120, "t4u": 0.95, "fti": 125}]}'
```

## 배포

### Docker Compose (권장)

```yaml
version: '3.8'
services:
  mysql:
    image: mysql:8.0
    environment:
      MYSQL_DATABASE: thyroid_db
      MYSQL_USER: acorn
      MYSQL_PASSWORD: acorn1234
    ports:
      - "3306:3306"

  flask:
    build: ./ml_server
    environment:
      ML_SERVICE_API_KEY: shared-secret
    ports:
      - "9000:9000"

  django:
    build: ./Thyroid_Backend
    environment:
      DEBUG: "False"
      ML_SERVICE_URL: http://flask:9000
      ML_SERVICE_API_KEY: shared-secret
    ports:
      - "8000:8000"
    depends_on:
      - mysql
      - flask

  frontend:
    build: ./Thyroid_Frontend
    ports:
      - "5173:5173"
    environment:
      VITE_API_BASE: http://django:8000
```

## 라이선스

이 프로젝트는 교육 목적으로 작성되었습니다.

## 기여

이슈 및 Pull Request를 환영합니다.

## 연락처

문의사항이 있으시면 프로젝트 관리자에게 연락해주세요.

---

**작성일**: 2025-11-03
**최종 수정**: 2025-11-04
