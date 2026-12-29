# Survey, Recommendation & CWI Flow

```mermaid
sequenceDiagram
    participant U as Student
    participant FE as recommend.html / script.js / cwi.html
    participant API as Flask (/survey, /recommend, /api/cwi, /download/pdf)
    U->>FE: Select category (STEM/CREATIVE/FINANCE/MEDICAL)
    FE->>API: GET /survey/{category}
    API-->>FE: 14 questions (q1..q14)
    U->>FE: Submit answers
    FE->>API: POST /recommend + X-CSRF-Token
    API-->>FE: Authoritative rule-based careers + exploratory disclaimer (experimental_ml.enabled=false)
    FE->>API: POST /api/cwi + X-CSRF-Token
    API-->>FE: Deterministic CWI (0-100, 30/30/20/12/8 weights)
    FE->>API: POST /download/pdf + X-CSRF-Token
    API-->>FE: application/pdf binary
```
