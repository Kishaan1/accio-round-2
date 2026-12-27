# CFO Memo: Zippto Night Owl (00:00–04:00 IST)

**TO:** Chief Financial Officer, Zippto  
**FROM:** Data Analytics  
**DATE:** 27 December 2026  
**SUBJECT:** **Decision on Night Owl Scaling & Free-Delivery Subsidy**

---

### Decision
**Do NOT scale Night Owl across all 4 cities in its current form, and immediately end the blanket free-delivery waiver.**  
Instead, **restructure Night Owl**:
1. **Pause or consolidate dark stores in Hyderabad and Gurugram**, which generate **78% of all night losses** (`₹-556,922` of `₹-714,893`).
2. **Retain Night Owl in Bengaluru (and conditionally Mumbai)** with a **₹25+ delivery fee** and **₹500+ minimum basket** (or consolidate from 4 to 2 hub stores per city).

---

### 3 Pieces of Evidence

1. **Night orders lose ₹24.36 per order (`₹-714,893` over 8 weeks) due to fixed store costs on low volume:**  
   Daytime orders earn **+₹94.88/order**. At night, variable margin before store costs is **+₹45.87/order** (lower AOV of `₹475.08` vs `₹575.30` day, higher rider cost of `₹58` vs `₹34–42`, and waived delivery fees). Once the **₹2,300/store-night** fixed cost (`16 night-enabled stores × 56 nights = ₹2,060,800`, or `₹70.23/order`) is included, night orders lose **₹-24.36/order**. Losses are concentrated in **Hyderabad (`₹-54.67/order`, `₹-276,700`)** and **Gurugram (`₹-53.49/order`, `₹-280,222`)**, whereas **Bengaluru (`₹-4.69/order`, `₹-47,253`)** is near breakeven and **Mumbai (`₹-12.34/order`, `₹-110,718`)** is recoverable.

2. **The free-delivery lift (+14.85%) was a temporary novelty effect that decayed to 0% by Week 16:**  
   Waiving the ₹25 delivery fee did **not** convert new night users (`21.53%` vs `21.18%`, `p = 0.377`) and did **not** lift AOV (`₹475.54` vs `₹474.54`, `p = 0.707`), only increasing repeat frequency among active night users (`3.47` vs `3.07`, `p = 2.17e-29`). Weekly lift **collapsed from +36.57% in Week 9 to -0.03% in Week 16**, while cutting pre-store contribution margin per assigned user by **-33.13%** (`₹25.71` vs `₹38.44`, `p = 7.31e-54`).

3. **Growth's "daytime habit halo" hypothesis is not supported by the data:**  
   In the randomised experiment, `free_delivery` users did not place significantly more post-launch day orders than `control` (`3.454` vs `3.421`, `p = 0.275`; Diff-in-Diff `p = 0.125`). Controlling for pre-launch (Weeks 1–8) order frequency and city in OLS confirms night users do not order more during the day (`coef = -0.033`, `p = 0.237`).

---

### Key Risks & Mitigations
- **Customer churn in Hyderabad & Gurugram:** Exiting ~5,000+ night orders/city risks frustrating ~4,000 active night users. *Mitigation:* Consolidate from 4 night-enabled stores to 1–2 central hub stores per city with a 20-minute SLA rather than full exit.
- **Operational quality at night:** Night refund rate is approximately 50% higher than day (**2.72% vs 1.81%**), despite higher on-time delivery (**80.31% vs 66.58%**). This may indicate inventory availability or picking issues during late-night shifts and warrants further investigation using refund reason codes.
- **8-week observation horizon:** While multi-quarter brand effects cannot be ruled out, the monotonic Week 9→16 decay (`+36.6% → 0.0%`) and 4-week forecast (`3,946` in W9 → `3,281` projected in W20) show demand is softening, not compounding.
