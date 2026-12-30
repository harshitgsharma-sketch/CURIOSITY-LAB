# 3 · उदयपुर का मानसून सूख नहीं रहा; 2027 के पूर्वानुमान पहले से दर्ज

**Check on the day:** `claim.html?id=mo-ud-trend`, `dashboard.html?id=forecasts` (Udaipur rows), `claim.html?id=ht-early`

## हिंदी (समाचार मसौदा)

**उदयपुर का मानसून घट नहीं रहा, अनिश्चित ज़रूर है — 2027 के लिए अनुमान सार्वजनिक रूप से दर्ज**

उदयपुर। “उदयपुर में अब पहले जैसी बारिश नहीं होती” — 1950 से अब तक के आँकड़े इस धारणा का साथ नहीं देते। Curiosity Lab की जाँच के अनुसार
जून–सितंबर की बारिश (सामान्य लगभग 524 मिमी) हर दशक लगभग 26 मिमी **बढ़ी** है, हालाँकि यह बढ़त साल-दर-साल के बड़े उतार-चढ़ाव के आगे छोटी है
और साबित नहीं होती।

वेबसाइट ने 2027 के लिए तीन अनुमान आँकड़े आने से पहले ही सार्वजनिक बही में दर्ज कर दिए हैं, ताकि बाद में उनकी ईमानदारी से जाँच हो सके:
मानसून की बारिश लगभग **500 मिमी** (80% संभावना से 303 से 828 मिमी के बीच), टिकने वाले मानसून की शुरुआत लगभग **15 जुलाई** (21 जून से 31 अगस्त
के बीच), और पहला 40 °C वाला दिन लगभग **27 अप्रैल** (7 अप्रैल से 11 मई के बीच)। पुराने आँकड़ों पर यही तरीक़े 70–81% बार सही दायरे में रहे।

## English

**Udaipur's monsoon isn't drying up; three 2027 forecasts are on the record before the season**

June–September rain has risen about 26 mm a decade since 1950 (not proven; normal ≈ 524 mm). The site's forecast ledger has locked
three 2027 forecasts: about 500 mm of monsoon rain (303–828), a monsoon onset that sticks around 15 July (21 June–31 August), and the
first 40 °C day around 27 April (7 April–11 May). In backtests these ranges caught the outcome 70–81% of the time.

## Numbers

| Item | Value | Source |
|---|---|---|
| Rain trend (`mo-ud-trend`) | +26 mm a decade, rank trend +0.30, p = 0.09 · Doesn't hold (no drying) | ERA5, 1950–2026 |
| 2027 monsoon rain (`udaipur-rain-v2`) | 500 mm (80% range 303–828) · backtest 81% of 47 monsoons | ledger, made 29 Dec 2026 |
| 2027 onset (`udaipur-onset`) | day 196 ≈ 15 Jul (172–243) · backtest 74% | ledger, 29 Dec 2026 |
| 2027 first 40 °C day (`udaipur-first40`) | day 117 ≈ 27 Apr (97–131) · backtest 70% | ledger, 29 Dec 2026 |
| Heat arrives earlier (`ht-early`) | first 40 °C day ≈ 26 Apr in the last 30 years vs 4 May in the first 30 · Partly holds | ERA5 |

## Caveats to keep

- These are simple statistical ranges, not IMD forecasts; "onset" here is a rain-based rule, not IMD's declared date.
- An 80% range is *meant* to miss about one year in five.
