# 4 · उदयपुर की हवा दिल्ली से कहीं साफ़, फिर भी ज़्यादातर दिन WHO सीमा से ऊपर

**Check on the day:** `claim.html?id=br-ud-clean` · Picture: the Hindi share card of `br-ud-clean`

## हिंदी (समाचार मसौदा)

**उदयपुर की हवा दिल्ली के मुक़ाबले एक-तिहाई प्रदूषित, लेकिन 10 में से 7 दिन WHO सीमा पार**

उदयपुर। झीलों के शहर की हवा दिल्ली से कहीं साफ़ है — यह धारणा आँकड़ों पर खरी उतरती है, पर पूरी कहानी इतनी सीधी नहीं। Curiosity Lab ने अगस्त
2022 से 1,609 दिनों के यूरोपीय CAMS वायु-गुणवत्ता मॉडल के आँकड़ों में दोनों शहरों के महीन कण (PM2.5) की तुलना की। एक आम दिन उदयपुर का स्तर
दिल्ली का लगभग **30%** रहा और 99% दिनों में उदयपुर की हवा दिल्ली से साफ़ थी।

लेकिन यही आँकड़े बताते हैं कि उदयपुर में भी **69% दिनों** में PM2.5 विश्व स्वास्थ्य संगठन (WHO) की दैनिक सीमा से ऊपर रहा। यानी “दिल्ली से
बेहतर” का मतलब “साफ़” नहीं है।

## English

**Udaipur's air is about a third as polluted as Delhi's, but above the WHO guideline on 7 days in 10**

On 1,609 days since August 2022, the CAMS air-quality model puts Udaipur's PM2.5 at about 30% of Delhi's on a typical day, lower on 99%
of days. It still exceeds the WHO daily guideline on 69% of days.

## Numbers

| Claim | Result | Verdict |
|---|---|---|
| Udaipur's air is far cleaner than Delhi's (`br-ud-clean`) | 30% of Delhi's on a typical day; lower on 99% of days; above WHO guideline on 69% | Holds up, one-sided p < 0.001 |

Data: CAMS (Copernicus) air-quality model for both cities, the same method for each; checked against Delhi's real US Embassy monitor
(correlation 0.66; the model reads ×0.94 the measured level).

## Caveats to keep

- Udaipur has no long public monitor record a script can read, so this is a **model**, not a measurement in Udaipur. It can't see
  local smoke (fireworks, burning).
- When the owner adds the free OpenAQ key, the page checks Udaipur against CPCB monitors as well.
