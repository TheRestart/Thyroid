# Thyroid Backend 프로젝트 문서

## 목차
1. [프로젝트 개요](#프로젝트-개요)
2. [기술 스택](#기술-스택)
3. [프로젝트 구조](#프로젝트-구조)
4. [데이터베이스 모델](#데이터베이스-모델)
5. [API 엔드포인트](#api-엔드포인트)
6. [인증 및 권한](#인증-및-권한)
7. [ML 서비스 연동](#ml-서비스-연동)
8. [설치 및 실행](#설치-및-실행)

---

## 프로젝트 개요

갑상선 질환 진단을 위한 Django REST Framework 기반 백엔드 API 서버입니다. 사용자 인증, 환자 관리, 그리고 외부 ML 서비스를 통한 갑상선 질환 예측 기능을 제공합니다.

### 주요 기능
- JWT 기반 사용자 인증 및 권한 관리 (일반/의사/관리자)
- 환자 정보 관리 (CRUD)
- 갑상선 질환 예측 및 이력 관리
- 외부 Flask ML 서비스 프록시
- 갑상선 데이터 레코드 저장

---

## 기술 스택

### 백엔드 프레임워크
- **Django 5.2.7**: 웹 프레임워크
- **Django REST Framework 3.16.1**: RESTful API 구축
- **djangorestframework-simplejwt 5.5.1**: JWT 인증

### 데이터베이스
- **MySQL**: 메인 데이터베이스
- **PyMySQL 1.1.2**: MySQL 드라이버

### 보안
- **bcrypt 5.0.0**: 비밀번호 해싱
- **django-cors-headers 4.9.0**: CORS 설정

### 데이터 처리
- **numpy 2.3.4**: 수치 연산
- **pandas 2.3.3**: 데이터 처리
- **scikit-learn 1.7.2**: 머신러닝
- **scipy 1.16.2**: 과학 계산

### 기타
- **requests 2.32.5**: HTTP 클라이언트 (ML 서비스 통신)
- **Pillow 12.0.0**: 이미지 처리
- **matplotlib 3.10.7**: 데이터 시각화

---

## 프로젝트 구조


```
Thyroid_Backend/
├── accounts/              # 사용자 인증 및 권한 관리
│   ├── models.py         # UserProfile 모델
│   ├── views.py          # 회원가입, 로그인, 권한 변경 API
│   ├── serializers.py    # 시리얼라이저
│   ├── permissions.py    # 커스텀 권한 클래스
│   ├── signals.py        # 사용자 생성 시그널
│   └── urls.py           # URL 라우팅
│
├── patients/              # 환자 및 예측 관리
│   ├── models.py         # Patient, Prediction 모델
│   ├── views.py          # 환자/예측 CRUD API
│   ├── serializers.py    # 시리얼라이저
│   └── urls.py           # URL 라우팅
│
├── thyroidapp/            # 갑상선 데이터 및 ML 통합
│   ├── models.py         # ThyroidRecord 모델
│   ├── api_views.py      # ML 서비스 프록시 (Schema, Data, Predict)
│   ├── api_urls.py       # API URL 라우팅
│   ├── ml_loader.py      # ML 모델 로더 (선택적)
│   └── management/       # Django 관리 커맨드
│       └── commands/
│           ├── init_thyroid.py       # 데이터 초기화
│           └── train_thyroid_model.py # 모델 훈련
│
├── thyroidsite/           # Django 프로젝트 설정
│   ├── settings.py       # 설정 파일
│   ├── urls.py           # 메인 URL 라우팅
│   ├── wsgi.py           # WSGI 설정
│   └── asgi.py           # ASGI 설정
│
├── data/                  # 갑상선 데이터셋
│   ├── thyroid0387.data
│   └── thyroid0387.names
│
├── media/                 # 미디어 파일 저장소
│   ├── models/           # ML 모델 파일
│   └── thyroid/          # 갑상선 관련 파일
│
├── static/                # 정적 파일
├── manage.py              # Django 관리 스크립트
└── requirements.txt       # Python 패키지 의존성
```

---

## 데이터베이스 모델

### 1. UserProfile (accounts/models.py)
사용자 역할(role) 관리를 위한 Django User 확장 모델

```python
class UserProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    role = models.CharField(
        max_length=20,
        choices=[
            ("general", "일반"),
            ("doctor", "의사"),
            ("admin", "관리자")
        ],
        default="general"
    )
```

**역할별 권한:**
- `general`: 기본 사용자 (예측 조회 가능, 저장 불가)
- `doctor`: 의사 (환자 관리, 예측 저장 가능)
- `admin`: 관리자 (모든 권한, 역할 변경 가능)

---

### 2. Patient (patients/models.py)
환자 정보 모델

```python
class Patient(models.Model):
    name = models.CharField(max_length=100)
    birth_date = models.DateField(null=True, blank=True)
    sex = models.CharField(max_length=1, choices=[("M","남"),("F","여")])
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
```

---

### 3. Prediction (patients/models.py)
환자별 갑상선 질환 예측 이력

```python
class Prediction(models.Model):
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE)
    features_json = models.JSONField()      # 입력 특성 데이터
    result = models.JSONField()             # ML 예측 결과
    predicted_at = models.DateTimeField(auto_now_add=True)
```

**저장 조건:**
- 의사 또는 관리자 권한 필요
- `patient_id`가 요청에 포함되어야 함

---

### 4. ThyroidRecord (thyroidapp/models.py)
갑상선 진단 데이터 레코드 (ML 학습/분석용)

**주요 필드:**
- `record_id`: 고유 레코드 ID
- `age`, `sex`: 환자 기본 정보
- Boolean 필드: `on_thyroxine`, `pregnant`, `thyroid_surgery` 등
- 측정값 필드: `tsh`, `t3`, `tt4`, `t4u`, `fti`, `tbg`
- `diagnosis`: 진단 결과

---

## API 엔드포인트

### 인증 API (`/api/auth/`)

| 메서드 | 엔드포인트 | 권한 | 설명 |
|--------|------------|------|------|
| POST | `/api/auth/register` | AllowAny | 회원가입 (JWT 토큰 반환) |
| POST | `/api/auth/login` | AllowAny | 로그인 (JWT 토큰 반환) |
| GET | `/api/auth/me` | IsAuthenticated | 현재 사용자 정보 조회 |
| POST | `/api/auth/change-role` | IsAdmin | 사용자 역할 변경 |
| GET | `/api/auth/users` | IsAdmin | 전체 사용자 목록 조회 |

**회원가입 요청 예시:**
```json
POST /api/auth/register
{
  "username": "user123",
  "password": "securepass",
  "email": "user@example.com"
}
```

**응답:**
```json
{
  "access": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "refresh": "eyJ0eXAiOiJKV1QiLCJhbGc..."
}
```

---

### 환자 관리 API (`/api/patients/`)

| 메서드 | 엔드포인트 | 권한 | 설명 |
|--------|------------|------|------|
| GET | `/api/patients/` | IsDoctorOrAdmin | 환자 목록 조회 |
| POST | `/api/patients/` | IsDoctorOrAdmin | 새 환자 등록 |
| GET | `/api/patients/{id}` | IsDoctorOrAdmin | 특정 환자 조회 |
| PUT/PATCH | `/api/patients/{id}` | IsDoctorOrAdmin | 환자 정보 수정 |
| DELETE | `/api/patients/{id}` | IsDoctorOrAdmin | 환자 삭제 |
| GET | `/api/patients/{patient_id}/predictions` | IsDoctorOrAdmin | 특정 환자의 예측 이력 조회 |

**환자 등록 예시:**
```json
POST /api/patients/
{
  "name": "홍길동",
  "birth_date": "1980-05-15",
  "sex": "M"
}
```

---

### 예측 관리 API (`/api/patients/predictions/`)

| 메서드 | 엔드포인트 | 권한 | 설명 |
|--------|------------|------|------|
| GET | `/api/patients/predictions/` | IsDoctorOrAdmin | 모든 예측 이력 조회 |
| POST | `/api/patients/predictions/` | IsDoctorOrAdmin | 예측 생성 (수동) |
| GET | `/api/patients/predictions/{id}` | IsDoctorOrAdmin | 특정 예측 조회 |
| PUT/PATCH | `/api/patients/predictions/{id}` | IsDoctorOrAdmin | 예측 수정 |
| DELETE | `/api/patients/predictions/{id}` | IsDoctorOrAdmin | 예측 삭제 |

---

### ML 서비스 API (`/api/`)

#### 1. 스키마 조회 (`/api/schema`)
```
GET /api/schema?minimal=0
```

**응답:** ML 모델의 입력 특성 스키마 반환
- `minimal=0`: 전체 스키마 (타입, 설명 포함)
- `minimal=1`: 특성명만 반환

---

#### 2. 데이터 요청 (`/api/data`)
```
POST /api/data
{
  "count": 50,        // 샘플 개수
  "start": 0,         // 시작 인덱스 (페이징)
  "sample": 1         // 샘플링 여부
}
```

**응답:**
```json
{
  "features": ["age", "sex", "tsh", ...],
  "rows": [[25, "F", 1.5, ...], ...],
  "row_count": 50,
  "total": 3772,
  "start": 0,
  "count": 50
}
```

---

#### 3. 예측 (`/api/predict`)
```
POST /api/predict?minimal=0
{
  "patient_id": 123,     // (선택) 환자 ID - 의사/관리자만 저장 가능
  "rows": [
    {
      "age": 45,
      "sex": "F",
      "tsh": 2.5,
      "t3": 1.8,
      ...
    }
  ]
}
```

**응답:**
```json
{
  "predictions": [
    {
      "class": "negative",
      "probabilities": {
        "negative": 0.85,
        "hyperthyroid": 0.10,
        "hypothyroid": 0.05
      }
    }
  ],
  "model_version": "1.0",
  "timestamp": "2025-11-03T20:30:00"
}
```

**저장 로직:**
- `patient_id`가 있고, 사용자가 의사/관리자인 경우 자동으로 Prediction 레코드 생성
- 일반 사용자는 예측 결과만 받음 (저장 안 됨)

---

## 인증 및 권한

### JWT 인증
- **Access Token**: 4시간 유효
- **Refresh Token**: 7일 유효
- **헤더 형식**: `Authorization: Bearer {access_token}`

### 권한 클래스 (accounts/permissions.py)

#### IsAdmin
- 관리자(admin) 역할만 허용
- Django superuser도 자동 허용

#### IsDoctorOrAdmin
- 의사(doctor) 또는 관리자(admin) 역할 허용
- Django superuser도 자동 허용

---

## ML 서비스 연동

### 설정 (thyroidsite/settings.py)

```python
ML_SERVICE_URL = os.getenv("ML_SERVICE_URL", "http://127.0.0.1:9000")
ML_SERVICE_TIMEOUT = 10  # 초
ML_SERVICE_API_KEY = os.getenv("ML_SERVICE_API_KEY", "")
ML_SCHEMA_TTL_SECONDS = 300  # 스키마 캐시 TTL (5분)
```

### 프록시 동작 방식

Django 백엔드는 ML 서비스의 **리버스 프록시** 역할을 수행합니다:

1. **SchemaView**: Flask `/schema` 엔드포인트 프록시
   - 스키마 캐싱 (TTL: 5분)
   - minimal 모드 지원

2. **DataRequestView**: Flask `/data` 엔드포인트 프록시
   - 페이징/샘플링 파라미터 전달

3. **PredictView**: Flask `/predict` 엔드포인트 프록시
   - 예측 결과 자동 저장 (의사/관리자 + patient_id 조건)

### 에러 처리

| 상황 | HTTP 상태 코드 | 응답 |
|------|----------------|------|
| ML 서비스 타임아웃 | 504 | `{"detail": "ML service timeout"}` |
| ML 서비스 연결 실패 | 503 | `{"detail": "ML service unreachable"}` |
| ML 서비스 에러 | 502 | `{"detail": "ML service error: ..."}` |

---

## 설치 및 실행

### 1. 환경 설정

```bash
# 가상환경 생성 및 활성화
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate  # Windows

# 패키지 설치
pip install -r requirements.txt
```

### 2. 데이터베이스 설정

**MySQL 설정 (thyroidsite/settings.py):**
```python
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": "thyroid_db",
        "USER": "acorn",
        "PASSWORD": "acorn1234",
        "HOST": "34.61.113.204",
        "PORT": "3306",
    }
}
```

**마이그레이션 실행:**
```bash
python manage.py makemigrations
python manage.py migrate
```

### 3. 초기 데이터 로드 (선택)

```bash
# 갑상선 데이터 초기화
python manage.py init_thyroid

# ML 모델 훈련
python manage.py train_thyroid_model
```

### 4. 슈퍼유저 생성

```bash
python manage.py createsuperuser
```

### 5. 서버 실행

```bash
# 개발 서버
python manage.py runserver

# 특정 포트
python manage.py runserver 0.0.0.0:8000
```

### 6. ML 서비스 실행 (별도)

Flask ML 서비스가 `http://127.0.0.1:9000`에서 실행 중이어야 합니다.

---

## 보안 고려사항

### 개발 환경 설정 (운영 환경에서 변경 필요)

**settings.py 수정 필요 항목:**

```python
# ⚠️ 개발용 설정 - 운영 환경에서 반드시 변경
DEBUG = False  # 운영: False
SECRET_KEY = 'your-secret-key'  # 운영: 환경변수 사용
ALLOWED_HOSTS = ["your-domain.com"]  # 운영: 실제 도메인
CORS_ALLOW_ALL_ORIGINS = False  # 운영: False
CORS_ALLOWED_ORIGINS = [
    "https://your-frontend-domain.com"
]
```

### 비밀번호 해싱

BCrypt를 우선 해셔로 사용:
```python
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.BCryptSHA256PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
```

---

## 관리자 기능

### Django Admin 접근

```
http://localhost:8000/admin/
```

관리 가능 항목:
- 사용자 및 UserProfile
- 환자 정보
- 예측 이력
- ThyroidRecord

---

## 트러블슈팅

### 1. MySQL 연결 오류
```bash
# PyMySQL 초기화 확인 (thyroidsite/__init__.py)
import pymysql
pymysql.install_as_MySQLdb()
```

### 2. JWT 토큰 만료
- Access Token: 4시간마다 갱신 필요
- Refresh Token으로 새 Access Token 발급

### 3. ML 서비스 연결 실패
```bash
# ML 서비스 상태 확인
curl http://127.0.0.1:9000/health

# 설정 확인
echo $ML_SERVICE_URL
```

### 4. CORS 에러
프론트엔드 도메인을 `CORS_ALLOWED_ORIGINS`에 추가:
```python
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",  # React 개발 서버
]
```

---

## 향후 개선 사항

1. **캐싱**: Redis 기반 응답 캐싱
2. **로깅**: 구조화된 로깅 시스템
3. **테스트**: 유닛/통합 테스트 작성
4. **API 문서**: Swagger/OpenAPI 자동 생성
5. **비동기 처리**: Celery를 통한 ML 예측 비동기화
6. **모니터링**: Sentry, Prometheus 연동

---

## 라이선스

이 프로젝트는 교육 목적으로 작성되었습니다.

---

## 연락처

문의사항이 있으시면 프로젝트 관리자에게 연락해주세요.
