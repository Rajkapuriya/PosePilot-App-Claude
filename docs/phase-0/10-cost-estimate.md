# 10 — Cost Estimate (indicative)

> All figures are rough planning estimates in USD, using list prices remembered at drafting time. **Re-price with official calculators before approval of any spend.** No paid resources will be provisioned without your explicit approval.

## 1. AI unit cost per photoshoot (4 previews)
| Step | Calls | Indicative unit | Cost |
|---|---|---|---|
| Input moderation (refs + scene) | 3 | free–$0.001 | ~$0.00 |
| Scene analysis (vision LLM, ~2k in / 800 out tokens) | 1 | ~$0.002–0.01 | $0.01 |
| Pose planning (LLM) | 1 | ~$0.002–0.01 | $0.01 |
| Image generation/edit | 4 × 1.3 (retry factor) = 5.2 | $0.04–0.08 | $0.21–0.42 |
| Quality judge + output moderation | 5.2 | ~$0.002 | $0.01 |
| Instructions (LLM) | 4 | ~$0.002 | $0.01 |
| Storage/egress (~6 MB/session/month) | — | — | < $0.005 |
| **Total per 4-preview session** | | | **≈ $0.25 – $0.46** |

Per *accepted* preview ≈ **$0.06 – $0.12**. Live camera guidance costs **$0** in AI (on-device).

## 2. Implications for pricing (configurable; for discussion)
- 1 credit = 1 preview. Free plan: e.g. 4 credits on signup (one session) ≈ $0.46 max acquisition cost/user.
- Credit packs must price ≥ ~3× AI cost after store fees (15–30%) and tax: e.g. 20 credits ≥ $2.99 equivalent (INR localised).
- Subscription with "monthly allowance" (e.g. 60 previews) — cost ceiling ~$7/user/month at worst-case pricing → requires price point above that after store cut, or a lower allowance. **No "unlimited".**

## 3. Infrastructure (monthly)
| Item | MVP / staging | Production (early, ≤10k MAU) |
|---|---|---|
| ECS Fargate API (2× 0.5 vCPU/1 GB) | $30 | $60 |
| Celery workers (I/O bound; 2× 0.5 vCPU) | $30 | $60–120 (autoscale) |
| RDS Postgres (t4g.small → t4g.medium, Multi-AZ prod) | $30 | $130 |
| ElastiCache Redis (t4g.micro/small) | $15 | $30–50 |
| S3 + CloudFront | $5 | $20–60 |
| NAT gateway (often overlooked) | $35 | $35–70 |
| CloudWatch/logs, Secrets Manager, KMS | $15 | $40 |
| Sentry / analytics (free tiers → paid) | $0 | $0–100 |
| SES email | $1 | $5 |
| **Infra subtotal** | **≈ $160** | **≈ $380 – $650** |

Third-party: Apple Developer $99/yr; Google Play $25 one-time; RevenueCat free up to a revenue threshold, then a % of tracked revenue (verify); EAS Build free tier or ~$19–99/mo plans (verify). Cheaper staging alternative: a single small VM with Docker Compose (~$20–40/mo) — recommended until beta.

## 4. Spend controls built in
Per-user daily cap, global daily provider budget (`provider_budgets`), alert at 50/80/100%, automatic generation pause at 100%, provider-console hard limits, cost recorded per call in `ai_provider_usage`, admin cost dashboard.
