# Viva tayyari: Irtaza Ahmed (03-168252-007)

## 30-second pitch (yaad kar lo)
"Olist ke 6.7% orders late hote hain. Maine propensity matching se prove kiya ke late hona khud review ko ~2 star gira deta hai, aur 1-2 star review ka chance 53 percentage points barh jata hai. Agar late orders 40% kam karein to saal mein ~1,077 bad reviews bachte hain. Sabse bara lever 68 worst sellers ka SLA, distance ke hisaab se promise date, aur same-state seller matching hai."

## Har stage ka ek-line jawab
- **Bronze:** 9 raw CSV bina tabdeeli ke land kiye (Fabric Lakehouse Files / local mirror).
- **Silver:**
  - Types theek kiye, duplicate reviews hataye (814), "lenght" typo fix kiya, categories ko English mein translate kiya.
  - Geolocation ko per-zip median par laya aur Brazil se bahar ke points hataye.
  - 22 Great Expectations checks lagaye, sab pass.
- **Gold:** Star schema: 2 fact (orders, order_items) + 4 dim (customer, seller, product, date). Integer surrogate keys, kyunke yeh text GUID se chhoti aur tez hain.
- **Semantic model:**
  - 40+ DAX measures, display folders mein.
  - RLS: 5 region roles + 1 dynamic role (USERPRINCIPALNAME se security table).
- **Report:** 3 pages: Executive Summary, Drill-down (Region > State > City), Diagnostics (what-if slider).
- **Optimization:**
  - Model 207 MB se 43 MB, seller query 538 ms se 23 ms, BPA violations 65 se 0.
  - Kaise: text keys ko int banaya, faltu columns aur 1M-row geolocation hataye, auto date/time off kiya, bi-directional aur M:M relationships khatam kiye.

## Statistics: sawal jo pooche ja sakte hain
- **Mann-Whitney kyun, t-test kyun nahi?**
  - Review score 1-5 ordinal hai, normal distribution nahi.
  - Mann-Whitney rank par chalta hai, is liye isme normality assumption nahi chahiye.
- **Effect size kyun?**
  - n ~96,000 hai, is liye chhota sa farq bhi "significant" aa jata hai.
  - Effect size (rank-biserial r = 0.64, Cohen's d = 1.71) batata hai ke farq kitna BARA hai.
- **Holm correction?**
  - 5 hypotheses test kiye, aur zyada tests ka matlab false positive ka zyada chance.
  - Holm family-wise error ko 5% par control karta hai aur Bonferroni se kam strict hai.
- **Bayesian A/B:**
  - Prior Beta(1,1) (uniform), likelihood Binomial, is liye posterior Beta(1+k, 1+n-k).
  - Posterior mean = (1+k)/(2+n). Yahi derivation appendix mein hai.
  - Simulation se P(cross-state worse) = 1.00 aur lift 35% (CI 30-40%) nikla.
  - **Fark (frequentist vs Bayesian):** p-value batata hai "agar farq na ho to yeh data kitna ajeeb hai". Bayesian seedha batata hai "B ke bura hone ka chance kitna hai".
- **Survival analysis kyun?**
  - Kuch orders kabhi deliver nahi hue. Unko drop karna bias hai.
  - Survival unhe "censored" maanta hai: humein pata hai ke itne din tak deliver nahi hue.
- **Kaplan-Meier vs Cox:**
  - KM har group ka curve deta hai. Median: Southeast 8.8 din, North 20.3 din.
  - Cox model kai variables ek saath control karta hai.
  - **Hazard ratio (HR) > 1 = jaldi delivery.** Same-state HR 1.94 ka matlab hai ~2x tez delivery.
- **C-index 0.70?** 70% pairs mein model sahi batata hai ke kaunsa order pehle deliver hoga. 0.5 random hota hai.
- **Propensity score matching:**
  - Har late order ke liye ek aisa on-time order dhoonda jiski distance, region, weight, freight, price, month sab milte julte hon.
  - Caliper 0.2 SD of logit rakha, aur balance check mein max SMD 0.031 aaya (0.1 se kam = balanced).
  - Phir farq sirf "late" ka hai, is liye yeh causal effect (ATT) hai.
- **ATT kya hai?** Average Treatment effect on the Treated: jo orders late hue, unpar late hone ka asar.
- **AIPW kyun?**
  - Doubly robust hai: agar propensity model ya outcome model mein se koi ek bhi sahi ho to estimate sahi rehta hai.
  - Iska result -2.00 aaya, jo PSM ke -2.01 ke barabar hai. Is se result robust hai.
- **Limitation (honestly batao):**
  - Unmeasured confounding ho sakti hai, jaise product quality.
  - Repeat purchase sirf ~3% hai, is liye revenue impact chhota (~R$2k) hai. Asal value rating aur ranking ki hai.

## DAX / Power BI sawal
- **DIVIDE kyun?** Zero se divide par error ke bajaye BLANK deta hai, aur safe aur tez hai.
- **Bi-directional relationship kyun bura hai?**
  - Ambiguity aur slow queries.
  - Galat totals bhi aa sakte hain. Before model mein late rate 8.1% aa raha tha jabke sahi 6.8% hai.
- **Star schema kyun?** VertiPaq compression aur simple filtering ki wajah se fast hai, aur DAX aasaan hoti hai.
- **RLS test kaise?** Modeling > View as > role select karo.
- **Late data drop aaye to?**
  - `python run_pipeline.py --drop folder` chalao.
  - Yeh naye CSV append karta hai, duplicates hatata hai, schema drift check karta hai, aur sab dobara build karta hai.
  - Phir Power BI mein Refresh dabao.

## Hand derivation (board par likhne ke liye)
1. Likelihood: θ^k (1-θ)^(n-k)
2. Prior Beta(a,b): θ^(a-1) (1-θ)^(b-1)
3. Posterior ∝ θ^(a+k-1) (1-θ)^(b+n-k-1), jo Beta(a+k, b+n-k) hai
4. Mean = (a+k)/(a+b+n). Jab a=b=1 ho to (1+k)/(2+n).
