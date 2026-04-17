# 🛡️ KavachAI
### AI-Powered Parametric Income Insurance for India's Gig Economy

![Next.js](https://img.shields.io/badge/Next.js_14-black?style=for-the-badge&logo=next.js&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-005571?style=for-the-badge&logo=fastapi)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-316192?style=for-the-badge&logo=postgresql&logoColor=white)
![Redis](https://img.shields.io/badge/redis-%23DD0031.svg?style=for-the-badge&logo=redis&logoColor=white)
![Gemini](https://img.shields.io/badge/Google_Gemini-8E75B2?style=for-the-badge&logo=google&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?style=for-the-badge&logo=python&logoColor=white)
![TimescaleDB](https://img.shields.io/badge/TimescaleDB-FDB515?style=for-the-badge&logo=timescale&logoColor=black)
![Supabase](https://img.shields.io/badge/Supabase-3ECF8E?style=for-the-badge&logo=supabase&logoColor=white)

> **Guidewire DEVTrails 2026 — Phase 1 (Seed) Submission**

---

**Pitch Deck- https://docs.google.com/presentation/d/1I-hUi19mfMP6534DZQ36BzXvBU8gahZz/edit?usp=sharing&ouid=117972819428610381312&rtpof=true&sd=true**

## 💥 The Number That Started Everything

> **₹2,400 crore.**
>
> That is the estimated value of income lost every single month by India's 2 million
> Q-Commerce delivery workers due to uncontrollable external disruptions — weather,
> pollution spikes, civic gridlock. Not lost to accidents. Not lost to illness. Lost to rain.
>
> Not one rupee of it is currently insured.

**KavachAI changes that.** We are an AI-powered parametric income insurance platform
that automatically detects real-world disruptions and pays workers for their lost hours —
no forms, no claims, no waiting. Money in their UPI account within 4 minutes of a
disruption being detected.

---

## 🎯 Persona & Segment

**Chosen segment: Grocery / Q-Commerce** — Blinkit, Zepto, Swiggy Instamart

We chose Q-Commerce workers because the 10-minute SLA delivery model makes them
the most financially vulnerable to short disruptions. A Blinkit partner operating on a
10-minute promise loses their entire earnings window the moment their dark store
suspends operations. Even a 90-minute disruption eliminates 20% of their daily income.

### Primary Persona — Rahul, Zepto Delivery Partner

| Attribute | Detail |
|-----------|--------|
| City | Bangalore (Koramangala dark store) |
| Average daily earnings | ₹1,200 |
| Working hours | 8 hrs/day, 6 days/week |
| Hourly income | ~₹150/hr |
| A 3-hour rain shutdown costs him | **₹450 — gone, uninsured** |
| Monthly disruption exposure | ~₹1,800–2,400/month |

Rahul does not have a bank loan or credit card buffer. That ₹450 is his dinner, his fuel,
his child's school fee. KavachAI gives him a ₹25/week safety net that pays him back
before he even gets home.

---

## ⚡ What KavachAI Does

KavachAI uses **parametric triggers** — objective, verifiable data thresholds — to fire
payouts automatically. No claims process. No paperwork. No settlement delay.
```
Disruption detected → threshold crossed → fraud verified → money sent → worker notified
                           Under 4 minutes. Zero human intervention.
```

**The six parametric triggers KavachAI monitors:**

| Trigger | Threshold | Data Source |
|---------|-----------|-------------|
| Heavy rainfall | > 40mm/hr | Open-Meteo API |
| Extreme heat | > 45°C | Open-Meteo API |
| Severe pollution | AQI > 350 | WAQI / CPCB API |
| Traffic gridlock | Congestion index > 80% | Google Maps Routes API |
| Civic disruption | Bandh / curfew / strike near zone | NewsData.io API |
| Platform shutdown | Zero deliveries from dark store for 30+ min | Platform webhook |

The **civic disruption trigger** — powered by real-time regional news monitoring via
NewsData.io — detects unplanned bandhs, curfews, and local strikes that cause income
loss without any measurable weather event. This directly addresses the social disruption
category outlined in the problem statement.

---

## 🗺️ Dark Store Node Architecture

KavachAI operates at the **dark store node level**, not the city level.

India's Q-Commerce network runs through ~3,000 dark stores, each serving a 2–3km
delivery radius. During onboarding, Rahul selects his primary dark store node. Every
parametric trigger is evaluated against **that specific node's coordinates** — not a
city-level polygon.

Node-level precision gives us three structural advantages:

- **Pricing accuracy:** Zone risk scores are node-specific, not averaged across an entire
  city. Rahul in Koramangala pays a different premium than a worker in Whitefield 18km
  away, because their actual disruption history is different.
- **Reduced fraud surface:** Spoofing a specific 2km node radius is meaningfully harder
  than spoofing a broad city polygon.
- **Better loss ratio:** We pay only workers whose exact operational zone was disrupted —
  not workers on the other side of the city where conditions were clear.

---

## 📋 Persona Scenarios & Application Workflow

### Scenario 1 — Heavy Rainfall (Environmental)
Rainfall crosses 40mm/hr within 2km of the Koramangala Blinkit dark store at 3:40pm.
Zepto suspends deliveries from that node. KavachAI detects the threshold breach,
cross-validates with zero delivery activity on the platform webhook, passes fraud
verification, and transfers ₹450 to Rahul's UPI by 3:45pm. 

### Scenario 2 — Civic Disruption (Social)
A local auto-rickshaw union calls an unannounced bandh in North Bangalore at 9am.
NewsData.io detects "Bangalore bandh" in regional news feeds. Google Maps traffic
index spikes to 85% on key delivery corridors. Platform webhook shows zero orders
processed for 35 minutes. All three signals align — social trigger fires, workers in the
affected node are compensated for the blocked hours.

### Scenario 3 — AQI Spike (Environmental)
AQI crosses 350 (Severe) in Delhi's Dwarka zone during winter. Delivery platforms
reduce outdoor worker slots by 60%. KavachAI's pollution trigger fires for all active
policy holders in that node. Income loss is calculated using the worker's historical
hourly rate × estimated blocked hours from the Prophet forecasting model.

### Scenario 4 — GPS Spoofing Attempt (Adversarial)
A coordinated group of 23 workers attempt to claim during a fabricated disruption. All
23 claims arrive within a 40-second window. The Isolation Forest model flags the claim
velocity anomaly. Cell tower triangulation shows 11 devices are not physically in the
claimed zone. All 23 claims are routed to manual review. Legitimate workers in the same
zone who claimed organically receive auto-approval within the normal 4-minute window.

### Full Application Workflow
```
ONBOARDING
──────────
Worker opens KavachAI PWA → enters phone number → receives OTP (Supabase Auth)
↓
Selects delivery platform + dark store node from map
↓
Inputs average weekly earnings (used for income loss estimation)
↓
XGBoost model generates zone risk score → premium tier assigned
↓
Worker purchases weekly policy via UPI (Razorpay) → policy activates instantly

MONITORING (runs continuously, every 5 minutes)
───────────────────────────────────────────────
FastAPI background worker polls all 6 signal sources for each active node
↓
Redis caches all readings (5-min TTL) → prevents API rate exhaustion
↓
BullMQ manages polling jobs → handles scale during mass disruption events

TRIGGER & PAYOUT
────────────────
Threshold crossed → parametric trigger engine evaluates (pure logic, <5ms)
↓
Claim job enqueued in BullMQ
↓
Multi-signal fraud verification (Isolation Forest + behavioral fingerprint)
↓
Confidence > 85%  → Auto-approve → Razorpay UPI transfer → done in < 4 min
Confidence 50–85% → Soft hold → 2-hour corroboration window → auto-release
Confidence < 50%  → Admin review queue → Gemini 1.5 Pro summary generated
↓
Gemini 1.5 Flash generates payout explanation in worker's language
↓
Supabase Realtime WebSocket pushes notification to worker's PWA
```

---

## 💰 Weekly Premium Model

Premiums are calculated weekly by the XGBoost risk model and recalibrated every
Monday morning using the latest 7 days of signal data.

**Model input features:**
- Dark store node coordinates + historical disruption frequency
- Seasonal weather volatility (monsoon index, summer heat index)
- Delivery density at the node (orders/hour baseline)
- Worker's personal claim history (new workers start at zone average)
- Prophet-predicted disruption probability for the coming 7 days

| Risk Tier | Weekly Premium | Weekly Coverage Cap | Example Node |
|-----------|---------------|--------------------:|--------------|
| Low | ₹15 | ₹500 | Koramangala, Bangalore |
| Medium | ₹25 | ₹800 | Andheri West, Mumbai |
| High | ₹40 | ₹1,200 | Dwarka Sector 6, Delhi |
| Surge (monsoon) | ₹55 | ₹1,500 | Chennai coastal nodes, Jul–Sep |

**Why weekly and not monthly or daily?**
Gig platforms pay workers weekly. A monthly premium creates a cash-flow mismatch —
workers paying from savings rather than fresh income. A daily premium creates decision
fatigue and high drop-off. Weekly aligns perfectly with the earnings cycle: worker gets
paid Friday, renews KavachAI Saturday, covered for next week. One decision, once a
week.

**Platform choice: Progressive Web App (PWA)**
Q-Commerce workers use low-to-mid range Android phones exclusively. A PWA built
with Next.js 14 delivers native-app performance on poor network conditions via offline
caching and server-side rendering — without requiring Play Store distribution. Workers
add the app to their home screen in one tap during onboarding.

---

## 🤖 AI & ML Integration

### ML Layer

**Model 1 — XGBoost: Disruption Risk Scoring & Dynamic Pricing**
- Input: node coordinates, 3-year rolling historical weather events, seasonal indices,
  delivery density, time-of-year
- Output: zone risk score (0–100) → maps to weekly premium tier
- Recalibrates every Monday with the latest 7 days of signal data
- XGBoost handles sparse tabular features and missing API data natively via built-in
  imputation — critical when signal APIs return gaps during the disruptions they're
  meant to detect

**Model 2 — Meta Prophet: Income Loss Estimation & Seasonality Forecasting**
- Input: disruption duration, worker's hourly rate, day-of-week, month, node-level
  historical delivery patterns
- Output: estimated rupee value of lost income → payout amount
- Handles seasonality natively — a Monday morning disruption costs differently than a
  Friday evening one; July in Mumbai costs differently than July in Hyderabad
- Also produces next-week disruption probability forecasts that feed the pricing model

**Model 3 — Isolation Forest: Fraud Detection**
- Unsupervised anomaly detection — no labeled fraud data required at launch
- Feature vector per claim: GPS accuracy score, cell tower delta, accelerometer
  variance, claim velocity, account age, device fingerprint cluster membership
- Outputs a fraud confidence score feeding the three-tier payout decision engine
- Improves continuously as confirmed fraud cases are fed back as labeled training data

### LLM Layer (Google Gemini API)

**Gemini 1.5 Flash — Worker-Facing**
- Powers the conversational assistant on the worker PWA
- Handles payout explanations, coverage status queries, policy details
- Responds in Hindi, Tamil, Kannada, Telugu — detected from device locale
- Target latency: < 800ms end-to-end
- Estimated cost: ~₹0.04 per interaction

**Gemini 1.5 Pro — Admin / Insurer Dashboard**
- Generates fraud investigation summaries for flagged claim clusters
- Produces weekly risk narratives: *"Next week's monsoon forecast for Mumbai coastal
  nodes indicates 73% probability of at least one trigger event. Recommend reviewing
  liquidity reserves for Zone MH-04 through MH-09."*
- Powers natural language queries on the Grafana dashboard

---

## 🛡️ Adversarial Defense & Anti-Spoofing Strategy

*Added in direct response to the Market Crash scenario: a coordinated GPS-spoofing
syndicate draining a parametric insurance platform's liquidity pool.*

### The Threat Model
A Telegram-coordinated syndicate uses GPS spoofing apps to fake worker locations
inside an active weather zone while physically at home, triggering mass simultaneous
false payouts and draining the liquidity pool before the system can respond.

### Layer 1 — Per-Claim Behavioral Fingerprint

KavachAI validates six independent signals per claim beyond raw GPS coordinates:

| Signal | Genuine Stranded Worker | GPS Spoofer |
|--------|------------------------|-------------|
| GPS accuracy radius | 15–80m (weather degrades signal) | <5m (software-generated) |
| Accelerometer variance | Micro-movement from rain/wind/fidgeting | Flat — stationary desk phone |
| Cell tower ID vs GPS delta | Tower polygon matches GPS claim | Tower places device 3–15km away |
| Platform app session | Active "waiting for orders" session | App offline or no recent heartbeat |
| Network latency pattern | Elevated (bad weather degrades signal) | Normal indoor latency |
| Historical zone presence | Worker has operated this node for weeks | New account or first claim |

### Layer 2 — Syndicate Detection (Cross-Claim Signals)

Coordinated fraud leaves patterns that individual validation cannot see:

- **Claim velocity:** More than 12 claims from the same node within a 90-second window
  triggers a batch hold. Genuine disruptions produce a staggered organic curve over
  10–20 minutes.
- **Device fingerprint clustering:** Each device's browser fingerprint (screen resolution,
  OS version, GPU renderer, font set) is hashed. More than 8 claims sharing a suspicious
  cluster fingerprint are flagged as potentially originating from a provisioning farm.
- **Account age cohort:** If more than 60% of claims in a batch come from accounts
  created within the last 14 days, the batch is flagged for review.
- **Telegram signal monitoring (Phase 3):** Public regional Telegram groups will be
  monitored for coordinated claim instructions using keyword detection in Hindi and
  regional languages during active trigger events.

### Layer 3 — Three-Tier UX Response

**Design principle: the burden of proof is on KavachAI, not the worker. We never ask
workers to prove they were disrupted. We hold payments only when our own confidence
is insufficient.**

**Tier 1 — Auto-Approve (fraud score > 85% clean):**
Payout fires immediately. Worker receives money and a Gemini-generated explanation
within 4-5 minutes. Zero friction for the vast majority of legitimate claims.

**Tier 2 — Soft Hold (fraud score 50–85% clean):**
Payout held up to 2 hours. System waits for corroborating signals automatically.
Worker does nothing.

**Tier 3 — Manual Flag (fraud score < 50% or syndicate pattern detected):**
Claim routed to admin queue with a Gemini Pro investigation summary. If review clears the
worker: payout fires immediately plus a ₹50 goodwill credit for the inconvenience.

### Why This Architecture Is Resilient

Defeating KavachAI's fraud detection requires simultaneously spoofing GPS coordinates
with realistic accuracy degradation, faking accelerometer motion patterns, using a cell
tower whose polygon matches the fake coordinates, maintaining a live platform app
session, ensuring device fingerprints don't cluster across the syndicate, and staggering
claim timing to avoid velocity detection. Defeating all six layers simultaneously at scale
is not feasible with consumer spoofing tools.

---

## 🏗️ System Architecture
```mermaid
graph TD
    subgraph Signals["Real-World Signals"]
        W[Open-Meteo\nWeather]
        A[WAQI\nAir Quality]
        T[Google Maps\nTraffic]
        N[NewsData.io\nCivic Alerts]
        P[Platform Webhook\nBlinkit · Zepto]
    end

    W & A & T & N & P --> C[(Redis Cache\n5-min TTL\nper dark store node)]

    C --> TE["Parametric Trigger Engine\nFastAPI — pure threshold logic\nNode-level evaluation"]

    TE -- "No trigger" --> BQ["BullMQ\nReschedule poll\nin 5 minutes"]
    TE -- "Trigger fired" --> ML["ML Microservice\nXGBoost · Prophet\nIncome loss estimate"]

    ML --> FD["Multi-Signal Fraud Engine\nIsolation Forest\nBehavioral fingerprint\nSyndicate detection"]

    FD -- "Score > 85%" --> PAY["Razorpay UPI\nInstant transfer < 4 min"]
    FD -- "Score 50-85%" --> HOLD["Soft Hold\n2-hr corroboration"]
    FD -- "Score < 50%" --> ADMIN["Admin Review\nGemini 1.5 Pro summary"]

    HOLD -- "Signals align" --> PAY
    PAY --> GEM["Gemini 1.5 Flash\nMultilingual explanation\nHindi · Tamil · Kannada"]
    GEM --> RT["Supabase Realtime\nWebSocket push"]
    RT --> APP["Worker PWA\nNext.js 14 + Tailwind"]

    ADMIN --> DASH["Insurer Dashboard\nGrafana + Gemini Pro\nLoss ratio · Fraud analytics"]
```

---

## 📊 Business Viability & Loss Ratio Model

### The Market

- ~2 million active Q-Commerce delivery workers in India (tier-1 + tier-2 cities)
- Average 3–4 disruption events per worker per month
- Average income loss per disruption event: ₹300–500
- **Total unprotected income lost monthly: ~₹2,400 crore**
- At 5% market penetration: 100,000 policies × ₹25/week = **₹1 crore weekly premium pool**

### Loss Ratio Projection

| Parameter | Value | Basis |
|-----------|-------|-------|
| Average weekly premium | ₹25 | Dynamic model output |
| Estimated disruption frequency | ~12% of policy-weeks | Historical Indian city weather data |
| Average payout per triggered event | ₹300 | Income × estimated disruption duration |
| Gross loss ratio | ~58% | (0.12 × ₹300) / ₹25 × 100 |
| Fraud rate post-detection | ~2% of claims | Isolation Forest expected performance |
| **Net loss ratio** | **~60%** | **Industry viable range: 55–70%** |

A 60% loss ratio means for every ₹25 collected, ₹15 goes to payouts and ₹10 covers
operations and profit margin. This is within the viable range for parametric insurance
products globally.

### Distribution Strategy

**B2B2C via platform partnerships** is our primary GTM path. For future scope, partnering directly with
Blinkit, Zepto, and Swiggy to bundle KavachAI as a native worker benefit — similar to
how ride-hailing platforms embed driver insurance. The platform handles distribution;
KavachAI handles the insurance logic.

---

## 🔮 Roadmap & Guidewire Integration Vision

### Phase 2 — Automation & Protection (Scale)
- Executable registration + onboarding flow with dark store node selection
- Dynamic weekly premium calculation engine (XGBoost, live)
- Six parametric triggers with real API integrations
- Razorpay UPI payout pipeline (test mode)
- Worker dashboard: coverage status, active policy, payout history

### Phase 3 — Scale & Optimise (Soar)
- Full multi-layer fraud detection with GPS anti-spoofing
- Civic disruption trigger via NewsData.io (live)
- Insurer dashboard: loss ratio analytics, next-week disruption forecasts
- Simulated disruption demo: trigger a live storm, watch end-to-end automated payout
- Final pitch deck with business viability presentation

### Guidewire Integration Vision

KavachAI is architected as a **parametric microservice layer** designed to integrate with
enterprise insurance policy administration systems. Our FastAPI backend exposes clean
REST endpoints for policy creation, trigger events, claim decisions, and payout status —
built to be consumed by any downstream platform.

In the context of Guidewire's product ecosystem:

- **PolicyCenter:** KavachAI's weekly policy creation API can be wrapped as a
  PolicyCenter plugin, enabling insurers running Guidewire to offer parametric gig worker
  products without rebuilding their core stack.
- **ClaimCenter:** Parametric trigger events publish as ClaimCenter claim objects, giving
  insurers full visibility into automated claim decisions within their existing workflows.
- **BillingCenter:** Weekly UPI premium collection via Razorpay syncs with BillingCenter
  for reconciliation and regulatory reporting compliance.

This positions KavachAI as the parametric intelligence layer that Guidewire-powered
insurers can integrate to enter the gig economy segment rapidly — without replacing
their existing infrastructure.

---

## 🛠️ Full Tech Stack

| Layer | Technology | Architectural Reason |
|-------|-----------|---------------------|
| Frontend | Next.js 14 + Tailwind CSS (PWA) | Server components for fast loads on low-end Android; no Play Store friction |
| Auth | Supabase Auth (Phone OTP) | Workers log in with mobile number only — no passwords |
| Backend | FastAPI (Python) | Same runtime as ML models — in-process inference, no extra HTTP hop |
| Job Queue | BullMQ on Redis | Concurrent claim processing during mass disruption events |
| Cache | Redis (Upstash) | 5-min TTL on all signal data — prevents API rate exhaustion at scale |
| Primary DB | PostgreSQL | Policy records, claims, worker profiles, payout ledger |
| Time-Series DB | TimescaleDB (PG extension) | Hyper-optimised storage for continuous weather/AQI/traffic readings |
| Risk Model | XGBoost | Superior tabular performance; native missing value handling |
| Fraud Model | Isolation Forest (scikit-learn) | Unsupervised — no labeled fraud data needed at launch |
| Forecasting | Meta Prophet | Seasonality-aware income loss estimation for Indian climate patterns |
| LLM (worker) | Gemini 1.5 Flash | Sub-second multilingual responses in Hindi and regional languages |
| LLM (admin) | Gemini 1.5 Pro | Deep reasoning for fraud cluster summaries and risk narratives |
| Real-time push | Supabase Realtime | WebSocket payout notifications |
| Payments | Razorpay (UPI Payouts API) | Instant UPI transfers, best India coverage |
| Weather | Open-Meteo API | Free, no API key required, hyper-local forecast grid |
| Air Quality | WAQI API | Free tier, all major Indian cities, CPCB integrated |
| Traffic | Google Maps Routes API | Real-time congestion index, full India road network |
| Civic Alerts | NewsData.io API | Real-time regional news for bandh/curfew/strike detection |
| Monitoring | Grafana Cloud | Claim rates, fraud scores, payout SLA, loss ratio dashboards |
| Hosting | Railway (MVP) → AWS ECS (scale) | Zero-DevOps for MVP; clean containerised migration path |

---

## 🚀 Getting Started
```bash
# Clone the repository
git clone https://github.com/yourusername/KavachAI.git
cd KavachAI

# Frontend
cd frontend
npm install
npm run dev

# Backend
cd ../backend
python3 -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt

# Environment variables
cp .env.example .env
# Required keys:
# GEMINI_API_KEY        — Google AI Studio
# SUPABASE_URL          — Supabase project URL
# SUPABASE_ANON_KEY     — Supabase anon key
# REDIS_URL             — Upstash Redis URL
# RAZORPAY_KEY_ID       — Razorpay test key
# RAZORPAY_KEY_SECRET   — Razorpay test secret
# WAQI_TOKEN            — aqicn.org token (free)
# NEWSDATA_API_KEY      — newsdata.io key (free tier)
# GOOGLE_MAPS_KEY       — Google Maps Routes API

uvicorn main:app --reload
```

---

*Built by Team CacheNova for Guidewire DEVTrails 2026.*
*KavachAI — because ₹2,400 crore of income deserves a shield.*
