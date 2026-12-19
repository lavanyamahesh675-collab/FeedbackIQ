/* FeedbackIQ — Zero-API-Key Browser Persistence Engine (GitHub Pages Edition)
 * Mirrors every Flask REST API endpoint using localStorage and transparent
 * rule-based analysis. Honestly labeled as local_fallback / local_only (never
 * claims responses came from live Groq API or Hindsight Cloud).
 */

const LocalBackend = (() => {
  const STORE_KEY = "feedbackiq_pages_state_v1";

  const CATEGORIES = [
    "Payments & Checkout",
    "Performance & Speed",
    "Authentication & Login",
    "Customer Support",
    "Delivery & Fulfillment",
    "Subscription & Billing",
    "Feature Requests",
    "User Experience",
    "General",
  ];

  function daysAgoIso(days) {
    const d = new Date(Date.now() - days * 86400000);
    return d.toISOString();
  }

  function nextId(arr) {
    return arr.reduce((m, x) => Math.max(m, x.id || 0), 0) + 1;
  }

  function codeFor(prefix, id) {
    return `${prefix}-${String(id).padStart(3, "0")}`;
  }

  function loadState() {
    try {
      const raw = localStorage.getItem(STORE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw);
        if (parsed && Array.isArray(parsed.feedback)) return parsed;
      }
    } catch (_) {}
    const fresh = {
      batches: [],
      feedback: [],
      decisions: [],
      evaluations: [],
      memory_events: [],
      snapshots: [],
    };
    saveState(fresh);
    // Pre-seed clearly-labeled demo workspace on first visit so judges see rich charts immediately
    seedDemoFull(fresh);
    return fresh;
  }

  function saveState(state) {
    try {
      localStorage.setItem(STORE_KEY, JSON.stringify(state));
    } catch (_) {}
  }

  // ---------------- Heuristic Analyzer (honestly labeled) ----------------
  function guessCategory(text) {
    const t = text.toLowerCase();
    const rules = [
      ["Payments & Checkout", ["payment", "checkout", "card", "stripe", "upi", "transaction", "declined", "refund", "failed charge", "amex", "visa"]],
      ["Authentication & Login", ["login", "log in", "sign in", "password", "otp", "2fa", "locked out", "auth", "logout", "session"]],
      ["Performance & Speed", ["slow", "lag", "freeze", "crash", "loading", "timeout", "latency", "performance", "hang", "seconds"]],
      ["Delivery & Fulfillment", ["delivery", "shipping", "late", "delayed", "package", "tracking", "courier", "on time"]],
      ["Subscription & Billing", ["subscription", "invoice", "billing", "charged twice", "renewal", "cancel plan", "pricing"]],
      ["Customer Support", ["support", "ticket", "agent", "response time", "customer service", "unhelpful", "reply"]],
      ["Feature Requests", ["feature", "would love", "please add", "wish", "export", "request", "integration", "slack", "digest", "role-based"]],
      ["User Experience", ["ui", "ux", "interface", "design", "confusing", "navigation", "clean", "easy to use", "intuitive", "onboarding"]],
    ];
    for (const [cat, kws] of rules) {
      if (kws.some((k) => t.includes(k))) return cat;
    }
    return "General";
  }

  function analyzeText(text) {
    const t = (text || "").toLowerCase();
    const negWords = ["fail", "failed", "failure", "error", "broken", "crash", "slow", "delay", "delayed", "late", "terrible", "awful", "worst", "bad", "poor", "charged twice", "timeout", "declined", "stuck", "cannot", "can't", "unable", "locked", "unhelpful", "disappointed", "frustrated", "angry", "bug", "issue", "problem", "freeze", "lags", "confusing"];
    const posWords = ["love", "great", "awesome", "amazing", "fast", "smooth", "helpful", "excellent", "resolved", "fixed", "improved", "seamless", "easy", "intuitive", "reliable", "happy", "satisfied", "thank", "wonderful", "perfect", "much better", "on time", "clean", "first try"];
    const negHits = negWords.filter((w) => t.includes(w)).length;
    const posHits = posWords.filter((w) => t.includes(w)).length;

    let sentiment = "Neutral", score = 0.0, emotion = "Neutral", severity = "Low";
    if (posHits > negHits) {
      sentiment = "Positive";
      score = Math.min(0.95, Number((0.45 + 0.12 * posHits).toFixed(2)));
      emotion = posHits >= 2 ? "Delighted" : "Satisfied";
      severity = "Low";
    } else if (negHits > posHits) {
      sentiment = "Negative";
      score = Math.max(-0.95, Number((-0.45 - 0.12 * negHits).toFixed(2)));
      if (["charged twice", "payment fail", "failed", "crash", "locked out", "cannot sign", "timeout", "declined", "504"].some((w) => t.includes(w))) {
        severity = "Critical";
        emotion = ["worst", "terrible", "twice", "awful"].some((w) => t.includes(w)) ? "Angry" : "Frustrated";
      } else if (["slow", "delay", "delayed", "poor", "unhelpful", "error", "broken", "freeze", "lags"].some((w) => t.includes(w))) {
        severity = "High";
        emotion = "Frustrated";
      } else {
        severity = "Medium";
        emotion = "Disappointed";
      }
    } else if (t.includes("would love") || t.includes("please add") || t.includes("feature")) {
      emotion = "Hopeful";
      score = 0.08;
    }

    const category = guessCategory(text);
    const themeMap = {
      "Payments & Checkout": sentiment === "Negative" ? "Checkout Payment Failures" : "Smooth Checkout Experience",
      "Authentication & Login": sentiment === "Negative" ? "Login & OTP Issues" : "Reliable Login Flow",
      "Performance & Speed": sentiment === "Negative" ? "Slow Application Performance" : "Fast App Performance",
      "Delivery & Fulfillment": sentiment === "Negative" ? "Delivery Delays" : "On-Time Delivery",
      "Subscription & Billing": sentiment === "Negative" ? "Billing & Renewal Issues" : "Clear Billing Experience",
      "Customer Support": sentiment === "Negative" ? "Slow Customer Support" : "Helpful Customer Support",
      "Feature Requests": "Customer Feature Request",
      "User Experience": sentiment === "Negative" ? "Usability Friction" : "Positive UX Feedback",
      General: "General Customer Feedback",
    };
    const recMap = {
      "Payments & Checkout": sentiment === "Negative" ? "Audit payment gateway retry logic, idempotency keys, and checkout error messaging." : "Maintain checkout reliability and monitor gateway success rates.",
      "Authentication & Login": sentiment === "Negative" ? "Investigate OTP delivery latency, session expiry, and add clear recovery links." : "Keep login streamlined and monitor auth telemetry.",
      "Performance & Speed": sentiment === "Negative" ? "Profile slow API endpoints, add caching, and optimize frontend asset payloads." : "Continue tracking core page performance budgets.",
      "Delivery & Fulfillment": sentiment === "Negative" ? "Coordinate with couriers on SLA alerts and proactive tracking updates." : "Preserve fulfillment SLAs and highlight fast delivery.",
      "Subscription & Billing": sentiment === "Negative" ? "Add duplicate-charge safeguards, clearer renewal reminders, and self-serve invoices." : "Keep transparent billing reminders active.",
      "Customer Support": sentiment === "Negative" ? "Reduce first-response SLA with automated triage and priority routing." : "Share positive support patterns in team playbooks.",
      "Feature Requests": "Log request in product backlog, estimate demand volume, and evaluate roadmap fit.",
      "User Experience": sentiment === "Negative" ? "Run usability review on the reported flow and simplify confusing steps." : "Reinforce this UX pattern across adjacent screens.",
      General: "Monitor incoming feedback for emerging patterns.",
    };

    const stop = new Set(["the", "and", "was", "for", "with", "that", "this", "have", "from", "very", "are", "but", "not", "you", "your", "when", "after", "has", "over", "than", "into"]);
    const keywords = [...new Set((t.match(/[a-z]{4,}/g) || []).filter((w) => !stop.has(w)))].slice(0, 5);

    return {
      sentiment,
      sentiment_score: score,
      category,
      issue_theme: themeMap[category] || category,
      severity,
      emotion,
      keywords,
      ai_summary: text.slice(0, 160).trim() + (text.length > 160 ? "..." : ""),
      ai_reasoning: `Local browser rule-based analysis (zero API key mode). Detected ${negHits} negative and ${posHits} positive indicator(s); classified as '${category}' with ${severity} severity.`,
      recommendation: recMap[category] || "Review feedback with the owning team.",
      analysis_engine: "local_fallback",
      analysis_model: "browser-heuristic-v1",
      analysis_status: "analyzed",
      analysis_error: "",
    };
  }

  function logMemory(state, { operation, category, title, content, response_text, metadata }) {
    const id = nextId(state.memory_events);
    const ev = {
      id,
      operation,
      category: category || "general",
      title: String(title || "Memory Event").slice(0, 180),
      content: String(content || ""),
      response_text: String(response_text || "Logged in local browser audit log (no Hindsight Cloud API key configured)."),
      status: "local_only",
      bank_id: "local-browser-log",
      error_message: "",
      metadata: metadata || {},
      created_at: new Date().toISOString(),
    };
    state.memory_events.unshift(ev);
    saveState(state);
    return { ok: false, status: "local_only", engine: "local_only", message: ev.response_text, event: ev };
  }

  // ---------------- Demo Datasets ----------------
  const BATCH1_SAMPLE = [
    ["Demo Customer — Aarav S.", "Web Checkout", 14, "My payment failed three times at checkout using my Visa card and I kept getting a generic timeout error."],
    ["Demo Customer — Priya M.", "Mobile App", 13, "Payment failed again on UPI checkout. Money was deducted temporarily and the order stayed stuck in pending."],
    ["Demo Customer — Daniel K.", "Web Checkout", 12, "Checkout crashed right after submitting payment and I was charged twice! Worst billing experience ever."],
    ["Demo Customer — Sneha R.", "Email", 12, "Payment gateway declined my valid debit card twice before finally working on the third try."],
    ["Demo Customer — Rohan T.", "Mobile App", 11, "Credit card payment keeps throwing HTTP 504 timeout during evening peak hours."],
    ["Demo Customer — Meera N.", "Web App", 11, "The dashboard takes over 8 seconds to load and feels very slow whenever I switch analytics tabs."],
    ["Demo Customer — Kabir V.", "Mobile App", 10, "OTP login codes take 4 minutes to arrive and by the time I enter them the session has expired."],
    ["Demo Customer — Ananya D.", "Support Chat", 10, "Customer support took 26 hours to reply to my urgent ticket and gave an unhelpful copy-paste response."],
    ["Demo Customer — Vikram B.", "Email", 9, "My order delivery was delayed by 3 days with no proactive tracking update from the courier."],
    ["Demo Customer — Sarah L.", "Web App", 9, "Subscription renewal billed me before sending any reminder email and finding the invoice was confusing."],
    ["Demo Customer — Arjun P.", "Mobile App", 8, "Login keeps locking me out after a password reset and I cannot sign in from Safari."],
    ["Demo Customer — Divya G.", "Web App", 8, "Reports page lags and freezes when exporting more than 500 records."],
    ["Demo Customer — Lucas W.", "Feature Portal", 7, "Would love a scheduled weekly CSV export and Slack integration so our product team stays updated automatically."],
    ["Demo Customer — Neha C.", "Web App", 7, "Love the new onboarding checklist! Setup was smooth, intuitive, and took less than five minutes."],
    ["Demo Customer — Ethan J.", "Mobile App", 6, "The mobile layout looks clean and easy to navigate, great job by the design team."],
    ["Demo Customer — Pooja H.", "Feature Portal", 6, "Please add role-based permissions so analysts can view insights without editing product decisions."],
  ];

  const BATCH2_SAMPLE = [
    ["Demo Customer — Karan S.", "Web Checkout", 4, "Checkout payment succeeded on the very first try and felt much faster and smoother than last week!"],
    ["Demo Customer — Maya P.", "Mobile App", 4, "Happy to see UPI payments working reliably now without getting stuck in pending status."],
    ["Demo Customer — Noah R.", "Web Checkout", 3, "Card checkout is much better now — instant confirmation receipt and zero timeout errors."],
    ["Demo Customer — Ishita K.", "Web Checkout", 3, "One minor payment failure happened on an international Amex card during retry, had to switch cards."],
    ["Demo Customer — Omar F.", "Web App", 2, "The dashboard is still slow on mobile data when loading historical charts for the full month."],
    ["Demo Customer — Tara M.", "Web App", 2, "Reports still freeze occasionally when filtering large datasets; performance needs more optimization."],
    ["Demo Customer — Siddharth L.", "Mobile App", 2, "Delivery arrived right on time today and tracking notifications were super helpful."],
    ["Demo Customer — Elena G.", "Support Chat", 1, "Support resolved my billing question in 15 minutes today — really friendly and helpful team!"],
    ["Demo Customer — Rahul D.", "Mobile App", 1, "Login failed twice on Android after the latest update and OTP verification kept timing out."],
    ["Demo Customer — Chloe B.", "Feature Portal", 1, "Would love an automated weekly digest email summarizing top negative trends and product decisions."],
    ["Demo Customer — Harsh A.", "Web Checkout", 0, "Seamless payment and instant invoice download. Great improvement since last week."],
    ["Demo Customer — Zoya N.", "Mobile App", 0, "OTP login still takes too long on my phone, definitely needs fixing before the next release."],
  ];

  function addBatchRecords(state, name, phase, isDemo, rows) {
    let existing = state.batches.find((b) => b.name === name);
    if (existing) return { batch: existing, created: [], already: true };
    const batch = {
      id: nextId(state.batches),
      name,
      source: isDemo ? "demo" : "csv",
      phase,
      is_demo: isDemo,
      description: isDemo ? "DEMO DATA (clearly labeled sample feedback)." : `CSV Upload (${name})`,
      created_at: new Date().toISOString(),
    };
    state.batches.push(batch);
    const created = [];
    for (const [customer, channel, dateVal, text] of rows) {
      const id = nextId(state.feedback);
      const analysis = analyzeText(text);
      const fb = {
        id,
        code: codeFor("FB", id),
        batch_id: batch.id,
        batch_name: batch.name,
        batch_phase: phase,
        text,
        customer_name: customer,
        channel,
        source_type: isDemo ? "demo" : "csv",
        is_demo: isDemo,
        feedback_date: typeof dateVal === "number" ? daysAgoIso(dateVal) : dateVal,
        ...analysis,
        retained_in_hindsight: false,
        hindsight_status: "local_only",
        created_at: new Date().toISOString(),
      };
      state.feedback.push(fb);
      created.push(fb);
    }
    saveState(state);
    return { batch, created, already: false };
  }

  function seedStep1(state) {
    const res = addBatchRecords(state, "Demo Batch 1 — Baseline Complaints", "baseline", true, BATCH1_SAMPLE);
    if (res.already) return { message: "Demo Batch 1 is already loaded.", batch: res.batch, already_loaded: true };
    const payNeg = res.created.filter((f) => f.category === "Payments & Checkout" && f.sentiment === "Negative");
    const retain = logMemory(state, {
      operation: "retain",
      category: "recurring_issue",
      title: "Demo Batch 1: Recurring Payment Failures",
      content: `[DEMO DATA] Identified ${payNeg.length} negative Payments & Checkout reports out of ${res.created.length} items (Visa/UPI failures, HTTP 504 timeouts, duplicate charge). Codes: ${payNeg.map((f) => f.code).join(", ")}.`,
      response_text: "Logged locally (no Hindsight Cloud API key configured). Set HINDSIGHT_API_KEY on Render/local Flask to persist to Hindsight Cloud.",
    });
    return { message: `Loaded ${res.created.length} demo records in Batch 1 (${payNeg.length} payment failures detected).`, batch: res.batch, payment_failures: payNeg.length, hindsight_retain: retain };
  }

  function seedStep2(state) {
    const existing = state.decisions.find((d) => d.related_issue === "Checkout Payment Failures" && d.is_demo);
    if (existing) return { message: "Demo payment decision is already recorded.", decision: existing, already_loaded: true };
    const id = nextId(state.decisions);
    const dec = {
      id,
      code: codeFor("DEC", id),
      related_issue: "Checkout Payment Failures",
      related_category: "Payments & Checkout",
      problem_description: "Recurring critical payment failures, HTTP 504 timeouts during peak hours, and duplicate charge complaints detected in Batch 1.",
      solution_description: "Implemented idempotency keys, automatic gateway failover with exponential backoff retry, upgraded checkout timeout thresholds, and clearer user-facing error states.",
      priority: "Critical",
      status: "Implemented",
      evaluation_status: "Pending Evaluation",
      notes: "Demo decision linked to Payments & Checkout before evaluating Batch 2.",
      decision_date: daysAgoIso(5),
      is_demo: true,
      retained_in_hindsight: false,
      hindsight_status: "local_only",
      created_at: new Date().toISOString(),
    };
    state.decisions.push(dec);
    const retain = logMemory(state, {
      operation: "retain",
      category: "product_decision",
      title: `Decision ${dec.code}: ${dec.related_issue}`,
      content: `[DEMO DATA] Implemented for Checkout Payment Failures: ${dec.solution_description}`,
      response_text: "Logged locally (browser demo mode).",
    });
    saveState(state);
    return { message: "Recorded demo payment improvement decision.", decision: dec, hindsight_retain: retain };
  }

  function seedStep3(state) {
    const res = addBatchRecords(state, "Demo Batch 2 — Post-Fix Follow-Up", "post_fix", true, BATCH2_SAMPLE);
    const recall = logMemory(state, {
      operation: "recall",
      category: "historical_comparison",
      title: "Batch 2 Recall: Payment Failures & Decision",
      content: "Previous checkout payment failures and implemented payment processing decision",
      response_text: "Recalled local audit context for Batch 1 payment failures & DEC-001 (browser demo mode).",
    });
    const comp = computeComparison(state, "Payments & Checkout");
    const reflect = logMemory(state, {
      operation: "reflect",
      category: "improvement_evaluation",
      title: "Batch 2 Reflect: Payment Improvement Impact",
      content: comp.summary || "Comparing baseline vs post-fix payment complaints.",
      response_text: comp.has_comparison ? `${comp.summary} Recommendation: ${comp.recommendation}` : comp.message,
    });
    const dec = state.decisions.find((d) => d.related_issue === "Checkout Payment Failures");
    if (dec && comp.has_comparison) {
      dec.evaluation_status = comp.outcome;
      dec.status = "Evaluated";
    }
    saveState(state);
    return { message: "Batch 2 processed and historical comparison completed.", batch: res.batch, comparison: comp, hindsight_recall: recall, hindsight_reflect: reflect };
  }

  function seedDemoFull(state) {
    seedStep1(state);
    seedStep2(state);
    seedStep3(state);
    generateInsightsObj(state);
  }

  // ---------------- Analytics ----------------
  function pct(part, total) {
    return total > 0 ? Number(((part / total) * 100).toFixed(1)) : 0;
  }

  function computeComparison(state, category = "Payments & Checkout") {
    let baseline = state.feedback.filter((f) => f.batch_phase === "baseline" && f.category === category);
    let postfix = state.feedback.filter((f) => f.batch_phase === "post_fix" && f.category === category);
    let mode = "batch_phase";
    if (!baseline.length || !postfix.length) {
      const allCat = state.feedback.filter((f) => f.category === category).sort((a, b) => a.feedback_date.localeCompare(b.feedback_date));
      if (allCat.length >= 4) {
        const mid = Math.floor(allCat.length / 2);
        baseline = allCat.slice(0, mid);
        postfix = allCat.slice(mid);
        mode = "chronological_split";
      } else {
        return {
          has_comparison: false,
          category,
          mode: "insufficient_data",
          message: `Import both a baseline and post-fix batch (or at least 4 records) for '${category}' to compare.`,
        };
      }
    }
    const bNeg = baseline.filter((i) => i.sentiment === "Negative").length;
    const pNeg = postfix.filter((i) => i.sentiment === "Negative").length;
    const bPos = baseline.filter((i) => i.sentiment === "Positive").length;
    const pPos = postfix.filter((i) => i.sentiment === "Positive").length;
    const bCrit = baseline.filter((i) => i.severity === "Critical").length;
    const pCrit = postfix.filter((i) => i.severity === "Critical").length;
    const bNegPct = pct(bNeg, baseline.length);
    const pNegPct = pct(pNeg, postfix.length);
    const bAvg = Number((baseline.reduce((s, x) => s + x.sentiment_score, 0) / baseline.length).toFixed(2));
    const pAvg = Number((postfix.reduce((s, x) => s + x.sentiment_score, 0) / postfix.length).toFixed(2));
    const sentDelta = Number((pAvg - bAvg).toFixed(2));
    let outcome = "Unchanged";
    if ((pNeg === 0 && bNeg > 0) || pNegPct < bNegPct - 10 || (pNeg < bNeg && sentDelta > 0.15)) outcome = "Improved";
    else if (pNegPct < bNegPct || sentDelta > 0.05) outcome = "Partially Improved";
    else if (pNegPct > bNegPct + 10 || sentDelta < -0.15) outcome = "Worsened";

    const rec =
      outcome === "Improved"
        ? `The improvement in ${category} appears effective, though ${pNeg} negative report(s) remain. Monitor weekly telemetry for residual edge cases.`
        : outcome === "Partially Improved"
        ? `${category} shows modest progress (${bNeg} -> ${pNeg} negative). Continue iteration on remaining high-severity issues.`
        : outcome === "Worsened"
        ? `Complaints in ${category} increased (${bNeg} -> ${pNeg}). Escalate root-cause investigation immediately.`
        : `No clear shift yet for ${category}. Collect more post-fix feedback before closing.`;

    return {
      has_comparison: true,
      category,
      mode,
      before_total: baseline.length,
      after_total: postfix.length,
      before_count: bNeg,
      after_count: pNeg,
      before_positive: bPos,
      after_positive: pPos,
      before_critical: bCrit,
      after_critical: pCrit,
      before_negative_pct: bNegPct,
      after_negative_pct: pNegPct,
      before_avg_sentiment: bAvg,
      after_avg_sentiment: pAvg,
      delta_count: pNeg - bNeg,
      delta_pct: bNeg > 0 ? Number((((pNeg - bNeg) / bNeg) * 100).toFixed(1)) : 0,
      sentiment_delta: sentDelta,
      outcome,
      summary: `Negative reports in ${category} changed from ${bNeg}/${baseline.length} (${bNegPct}%) to ${pNeg}/${postfix.length} (${pNegPct}%), while average sentiment shifted from ${bAvg} to ${pAvg} (${outcome}).`,
      recommendation: rec,
    };
  }

  function computeOverview(state, params = {}) {
    let items = [...state.feedback];
    if (params.category && params.category !== "All") items = items.filter((i) => i.category === params.category);
    if (params.date_from) items = items.filter((i) => i.feedback_date.slice(0, 10) >= params.date_from);
    if (params.date_to) items = items.filter((i) => i.feedback_date.slice(0, 10) <= params.date_to);
    items.sort((a, b) => a.feedback_date.localeCompare(b.feedback_date));

    const total = items.length;
    const pos = items.filter((i) => i.sentiment === "Positive").length;
    const neg = items.filter((i) => i.sentiment === "Negative").length;
    const neu = items.filter((i) => i.sentiment === "Neutral").length;
    const critical = items.filter((i) => i.severity === "Critical").length;
    const demoCount = items.filter((i) => i.is_demo).length;

    const themeGroups = {};
    for (const i of items) {
      if (i.sentiment === "Negative") {
        (themeGroups[i.issue_theme] ||= []).push(i);
      }
    }
    const recurring = Object.entries(themeGroups)
      .filter(([, g]) => g.length >= 2)
      .map(([theme, g]) => {
        const critCnt = g.filter((x) => x.severity === "Critical").length;
        const batches = new Set(g.map((x) => x.batch_id).filter(Boolean)).size;
        return {
          theme,
          category: g[0].category,
          count: g.length,
          critical_count: critCnt,
          batches_affected: batches,
          avg_sentiment: Number((g.reduce((s, x) => s + x.sentiment_score, 0) / g.length).toFixed(2)),
          severity: critCnt > 0 ? "Critical" : g.length >= 3 ? "High" : "Medium",
          recommendation: g[0].recommendation,
          example_codes: g.slice(0, 3).map((x) => x.code),
          status: batches >= 2 ? "Escalating" : "Recurring",
        };
      })
      .sort((a, b) => b.critical_count - a.critical_count || b.count - a.count);

    const emerging = [];
    if (items.length) {
      const maxTime = Math.max(...items.map((i) => new Date(i.feedback_date).getTime()));
      const cutoff = maxTime - 7 * 86400000;
      const recMap = {}, oldMap = {};
      for (const i of items) {
        if (i.sentiment !== "Negative") continue;
        const map = new Date(i.feedback_date).getTime() >= cutoff ? recMap : oldMap;
        map[i.issue_theme] = (map[i.issue_theme] || 0) + 1;
      }
      for (const [theme, cnt] of Object.entries(recMap)) {
        const prev = oldMap[theme] || 0;
        if (prev === 0 || cnt > prev) {
          const cat = (items.find((i) => i.issue_theme === theme) || {}).category || "General";
          emerging.push({ theme, category: cat, recent_count: cnt, previous_count: prev, trend: prev === 0 ? "New" : `+${cnt - prev}` });
        }
      }
    }

    const catCounts = {};
    const sevCounts = { Critical: 0, High: 0, Medium: 0, Low: 0 };
    const daily = {};
    for (const i of items) {
      catCounts[i.category] = (catCounts[i.category] || 0) + 1;
      sevCounts[i.severity] = (sevCounts[i.severity] || 0) + 1;
      const d = i.feedback_date.slice(0, 10);
      daily[d] ||= { total: 0, positive: 0, negative: 0, neutral: 0 };
      daily[d].total++;
      daily[d][i.sentiment.toLowerCase()]++;
    }
    const topCategories = Object.entries(catCounts).map(([category, count]) => ({ category, count })).sort((a, b) => b.count - a.count);
    const dates = Object.keys(daily).sort();

    // Baseline vs post-fix progress
    const baseItems = state.feedback.filter((i) => i.batch_phase === "baseline");
    const postItems = state.feedback.filter((i) => i.batch_phase === "post_fix");
    const progressCats = [...new Set([...baseItems, ...postItems].map((i) => i.category))].sort();
    const improvement_progress = {
      has_data: baseItems.length > 0 && postItems.length > 0,
      labels: progressCats,
      baseline_neg_pct: progressCats.map((c) => {
        const s = baseItems.filter((i) => i.category === c);
        return s.length ? pct(s.filter((i) => i.sentiment === "Negative").length, s.length) : 0;
      }),
      postfix_neg_pct: progressCats.map((c) => {
        const s = postItems.filter((i) => i.category === c);
        return s.length ? pct(s.filter((i) => i.sentiment === "Negative").length, s.length) : 0;
      }),
    };

    return {
      kpis: {
        total_feedback: total,
        positive_count: pos,
        negative_count: neg,
        neutral_count: neu,
        positive_pct: pct(pos, total),
        negative_pct: pct(neg, total),
        neutral_pct: pct(neu, total),
        critical_issues: critical,
        recurring_complaints: recurring.length,
        emerging_issues: emerging.length,
        product_decisions: state.decisions.length,
        demo_records: demoCount,
        real_records: total - demoCount,
      },
      charts: {
        sentiment_distribution: { labels: ["Positive", "Negative", "Neutral"], values: [pos, neg, neu] },
        volume_over_time: {
          labels: dates,
          total: dates.map((d) => daily[d].total),
          positive: dates.map((d) => daily[d].positive),
          negative: dates.map((d) => daily[d].negative),
          neutral: dates.map((d) => daily[d].neutral),
        },
        by_category: { labels: topCategories.map((c) => c.category), values: topCategories.map((c) => c.count) },
        severity_distribution: { labels: Object.keys(sevCounts), values: Object.values(sevCounts) },
        top_recurring: { labels: recurring.slice(0, 6).map((r) => r.theme), values: recurring.slice(0, 6).map((r) => r.count) },
        improvement_progress,
      },
      top_categories: topCategories,
      recurring_issues: recurring,
      emerging_issues: emerging,
      recommended_actions: recurring.slice(0, 4).map((r) => ({
        title: r.theme,
        category: r.category,
        priority: r.severity,
        reason: `${r.count} negative reports across ${Math.max(1, r.batches_affected)} batch(es).`,
        action: r.recommendation,
      })),
      recent_feedback: [...items].sort((a, b) => b.feedback_date.localeCompare(a.feedback_date)).slice(0, 8),
      recent_decisions: [...state.decisions].sort((a, b) => b.decision_date.localeCompare(a.decision_date)).slice(0, 5),
      recent_memory_events: state.memory_events.slice(0, 8),
    };
  }

  function bucketKey(iso, gran) {
    const d = new Date(iso);
    if (gran === "monthly") return iso.slice(0, 7);
    if (gran === "weekly") {
      const jan1 = new Date(d.getUTCFullYear(), 0, 1);
      const week = Math.ceil(((d - jan1) / 86400000 + jan1.getUTCDay() + 1) / 7);
      return `${d.getUTCFullYear()}-W${String(week).padStart(2, "0")}`;
    }
    return iso.slice(0, 10);
  }

  function computeTrends(state, params = {}) {
    const gran = ["daily", "weekly", "monthly"].includes(params.granularity) ? params.granularity : "daily";
    let items = [...state.feedback];
    if (params.category && params.category !== "All") items = items.filter((i) => i.category === params.category);
    if (params.date_from) items = items.filter((i) => i.feedback_date.slice(0, 10) >= params.date_from);
    if (params.date_to) items = items.filter((i) => i.feedback_date.slice(0, 10) <= params.date_to);

    const buckets = {};
    const catTrend = {};
    for (const i of items) {
      const k = bucketKey(i.feedback_date, gran);
      buckets[k] ||= { total: 0, positive: 0, negative: 0, neutral: 0 };
      buckets[k].total++;
      buckets[k][i.sentiment.toLowerCase()]++;
      catTrend[i.category] ||= {};
      catTrend[i.category][k] = (catTrend[i.category][k] || 0) + 1;
    }
    const periods = Object.keys(buckets).sort();
    const ov = computeOverview(state, params);
    const catEntries = Object.entries(catTrend).sort((a, b) => Object.values(b[1]).reduce((x, y) => x + y, 0) - Object.values(a[1]).reduce((x, y) => x + y, 0)).slice(0, 6);
    const category_trends = {};
    for (const [cat, map] of catEntries) category_trends[cat] = periods.map((p) => map[p] || 0);

    return {
      granularity: gran,
      periods,
      series: periods.map((p) => ({ period: p, ...buckets[p], satisfaction_pct: pct(buckets[p].positive, buckets[p].total) })),
      category_trends,
      recurring_issues: ov.recurring_issues,
      emerging_issues: ov.emerging_issues,
      comparison: computeComparison(state, params.category && params.category !== "All" ? params.category : "Payments & Checkout"),
    };
  }

  function generateInsightsObj(state) {
    const ov = computeOverview(state);
    const k = ov.kpis;
    const byCat = {};
    for (const f of state.feedback) (byCat[f.category] ||= []).push(f);
    const themes = [], recommendations = [];
    for (const [cat, list] of Object.entries(byCat).sort((a, b) => b[1].length - a[1].length).slice(0, 5)) {
      const negList = list.filter((x) => x.sentiment === "Negative");
      const critList = list.filter((x) => x.severity === "Critical");
      const priority = critList.length ? "Critical" : negList.length >= 2 ? "High" : negList.length ? "Medium" : "Low";
      themes.push({
        theme: list[0].issue_theme,
        category: cat,
        sentiment: negList.length > list.length / 2 ? "Negative" : list.filter((x) => x.sentiment === "Positive").length > list.length / 2 ? "Positive" : "Mixed",
        priority,
        count: list.length,
        why: `${negList.length} negative and ${critList.length} critical report(s) out of ${list.length} total in '${cat}'.`,
        example_codes: list.slice(0, 3).map((x) => x.code),
      });
      if (negList.length) {
        recommendations.push({
          title: `Resolve recurring friction in ${cat}`,
          category: cat,
          priority,
          rationale: `Driven by ${negList.length} negative report(s) (${critList.length} critical).`,
          action: negList[0].recommendation,
        });
      }
    }
    const topCat = ov.top_categories[0] ? ov.top_categories[0].category : "General";
    const snap = {
      id: nextId(state.snapshots),
      engine: "local_fallback",
      model: "browser-heuristic-v1",
      feedback_count: k.total_feedback,
      executive_summary: `Across ${k.total_feedback} feedback record(s), ${k.negative_pct}% are negative and ${k.positive_pct}% are positive, with ${k.critical_issues} critical issue(s). '${topCat}' holds the highest volume. (Generated locally in Zero-API-Key browser mode.)`,
      payload: {
        themes,
        recommendations,
        emerging_risks: themes.filter((t) => ["Critical", "High"].includes(t.priority)).map((t) => `${t.category}: ${t.count} report(s) at ${t.priority} priority`),
      },
      created_at: new Date().toISOString(),
    };
    state.snapshots.unshift(snap);
    saveState(state);
    return snap;
  }

  // ---------------- CSV Parser ----------------
  function parseCsv(text) {
    const rows = [];
    let cur = "", inQuotes = false, row = [];
    for (let i = 0; i < text.length; i++) {
      const ch = text[i];
      if (ch === '"') {
        if (inQuotes && text[i + 1] === '"') { cur += '"'; i++; }
        else inQuotes = !inQuotes;
      } else if (ch === "," && !inQuotes) { row.push(cur); cur = ""; }
      else if ((ch === "\n" || ch === "\r") && !inQuotes) {
        if (cur !== "" || row.length) { row.push(cur); rows.push(row); row = []; cur = ""; }
      } else cur += ch;
    }
    if (cur !== "" || row.length) { row.push(cur); rows.push(row); }
    return rows;
  }

  // ---------------- Router ----------------
  async function handle(rawUrl, method = "GET", body = null) {
    const state = loadState();
    const [path, qs] = rawUrl.split("?");
    const params = Object.fromEntries(new URLSearchParams(qs || ""));

    if (path === "/api/status" && method === "GET") {
      return {
        groq: { configured: false, model: "browser-heuristic-v1", mode: "not_configured", message: "Zero-API-Key browser mode: analyses use transparent local heuristics." },
        hindsight: {
          configured: false,
          mode: "not_configured",
          bank_id: "local-browser-log",
          message: "Zero-API-Key browser mode: Retain/Recall/Reflect events are stored locally in your browser (localStorage). Deploy to Render with HINDSIGHT_API_KEY for live Hindsight Cloud sync.",
          counts: {
            total: state.memory_events.length,
            retain: state.memory_events.filter((e) => e.operation === "retain").length,
            recall: state.memory_events.filter((e) => e.operation === "recall").length,
            reflect: state.memory_events.filter((e) => e.operation === "reflect").length,
            live_events: 0,
            local_only_events: state.memory_events.length,
          },
        },
        categories: CATEGORIES,
        counts: {
          feedback: state.feedback.length,
          demo_feedback: state.feedback.filter((f) => f.is_demo).length,
          batches: state.batches.length,
          decisions: state.decisions.length,
          memory_events: state.memory_events.length,
        },
      };
    }

    if (path === "/api/dashboard/overview" && method === "GET") return computeOverview(state, params);
    if (path === "/api/trends" && method === "GET") return computeTrends(state, params);
    if (path === "/api/comparison" && method === "GET") return computeComparison(state, params.category || "Payments & Checkout");

    if (path === "/api/feedback" && method === "GET") {
      let list = [...state.feedback];
      const q = (params.search || "").toLowerCase();
      if (q) list = list.filter((f) => `${f.code} ${f.text} ${f.customer_name} ${f.issue_theme} ${f.category}`.toLowerCase().includes(q));
      if (params.sentiment && params.sentiment !== "All") list = list.filter((f) => f.sentiment === params.sentiment);
      if (params.category && params.category !== "All") list = list.filter((f) => f.category === params.category);
      if (params.severity && params.severity !== "All") list = list.filter((f) => f.severity === params.severity);
      if (params.date_from) list = list.filter((f) => f.feedback_date.slice(0, 10) >= params.date_from);
      if (params.date_to) list = list.filter((f) => f.feedback_date.slice(0, 10) <= params.date_to);
      const sortBy = params.sort_by || "date";
      list.sort((a, b) => {
        if (sortBy === "score") return b.sentiment_score - a.sentiment_score;
        if (sortBy === "severity") return b.severity.localeCompare(a.severity);
        if (sortBy === "category") return a.category.localeCompare(b.category);
        return b.feedback_date.localeCompare(a.feedback_date);
      });
      return { feedback: list, total: list.length };
    }

    if (path === "/api/feedback" && method === "POST") {
      const text = String((body && body.text) || "").trim();
      if (text.length < 5) throw new Error("Please enter at least 5 characters of feedback.");
      const id = nextId(state.feedback);
      const fb = {
        id,
        code: codeFor("FB", id),
        batch_id: null,
        batch_name: null,
        batch_phase: "general",
        text,
        customer_name: (body.customer_name || "Anonymous").trim(),
        channel: body.channel || "Web App",
        source_type: "manual",
        is_demo: false,
        feedback_date: body.feedback_date ? new Date(body.feedback_date).toISOString() : new Date().toISOString(),
        ...analyzeText(text),
        retained_in_hindsight: false,
        hindsight_status: "local_only",
        created_at: new Date().toISOString(),
      };
      state.feedback.push(fb);
      if (fb.sentiment === "Negative" && ["Critical", "High"].includes(fb.severity)) {
        logMemory(state, { operation: "retain", category: "customer_complaint", title: `Issue ${fb.code}: ${fb.issue_theme}`, content: `${fb.category} (${fb.severity}): ${fb.text}` });
      }
      saveState(state);
      return { feedback: fb };
    }

    if (path === "/api/feedback/upload-csv" && method === "POST") {
      const file = body.get("file");
      if (!file) throw new Error("No CSV file selected.");
      const raw = await file.text();
      const rows = parseCsv(raw.replace(/^\uFEFF/, ""));
      if (rows.length < 2) throw new Error("CSV must have a header row and at least one data row.");
      const headers = rows[0].map((h) => h.trim().toLowerCase());
      const textIdx = headers.findIndex((h) => ["feedback", "text", "comment", "review", "message", "description"].includes(h));
      if (textIdx === -1) throw new Error("CSV must include a 'feedback', 'text', 'comment', or 'review' column.");
      const nameIdx = headers.findIndex((h) => ["customer_name", "customer", "user", "name"].includes(h));
      const chIdx = headers.findIndex((h) => ["channel", "source", "platform"].includes(h));
      const dtIdx = headers.findIndex((h) => ["date", "feedback_date", "created_at"].includes(h));
      const parsedRows = [];
      let skipped = 0;
      for (const r of rows.slice(1)) {
        const txt = (r[textIdx] || "").trim();
        if (txt.length < 4) { skipped++; continue; }
        const dt = dtIdx >= 0 && r[dtIdx] && !isNaN(Date.parse(r[dtIdx])) ? new Date(r[dtIdx]).toISOString() : new Date().toISOString();
        parsedRows.push([nameIdx >= 0 ? (r[nameIdx] || "CSV Import").trim() : "CSV Import", chIdx >= 0 ? (r[chIdx] || "CSV Upload").trim() : "CSV Upload", dt, txt]);
      }
      if (!parsedRows.length) throw new Error("No valid feedback rows found.");
      const batchName = (body.get("batch_name") || file.name.replace(/\.csv$/i, "")).trim();
      const phase = body.get("phase") || "general";
      const res = addBatchRecords(state, batchName, phase, false, parsedRows);
      logMemory(state, { operation: "retain", category: "batch_summary", title: `CSV Batch: ${res.batch.name}`, content: `Uploaded ${res.created.length} feedback items (${phase}).` });
      return { batch: res.batch, imported: res.created.length, skipped };
    }

    const fbMatch = path.match(/^\/api\/feedback\/(\d+)(\/analyze)?$/);
    if (fbMatch) {
      const id = Number(fbMatch[1]);
      const idx = state.feedback.findIndex((f) => f.id === id);
      if (idx === -1) throw new Error("Feedback not found.");
      if (method === "GET") return state.feedback[idx];
      if (method === "DELETE") { state.feedback.splice(idx, 1); saveState(state); return { deleted: true }; }
      if (method === "POST" && fbMatch[2]) {
        Object.assign(state.feedback[idx], analyzeText(state.feedback[idx].text));
        saveState(state);
        return { feedback: state.feedback[idx] };
      }
    }

    if (path === "/api/insights" && method === "GET") return { snapshot: state.snapshots[0] || null, overview: computeOverview(state) };
    if (path === "/api/insights/generate" && method === "POST") return { snapshot: generateInsightsObj(state), overview: computeOverview(state) };

    if (path === "/api/assistant/ask" && method === "POST") {
      const q = String((body && body.question) || "").trim();
      if (!q) throw new Error("Please enter a question.");
      const ov = computeOverview(state);
      const ql = q.toLowerCase();
      const recall = logMemory(state, { operation: "recall", category: "ai_assistant", title: `Assistant Recall: ${q.slice(0, 60)}`, content: q });
      const words = ql.replace(/\?/g, "").split(/\s+/).filter((w) => w.length >= 4);
      const matching = [...state.feedback]
        .map((f) => ({ s: words.filter((w) => `${f.text} ${f.category} ${f.issue_theme}`.toLowerCase().includes(w)).length + (f.sentiment === "Negative" && /complain|unhappy|issue|fail|priorit/.test(ql) ? 1 : 0), f }))
        .sort((a, b) => b.s - a.s)
        .slice(0, 5)
        .map((x) => x.f);

      const compCat = ql.includes("payment") ? "Payments & Checkout" : (ov.top_categories[0]?.category || "Payments & Checkout");
      const comp = computeComparison(state, compCat);
      const lines = ["Mode: Zero-API-Key Browser Edition (grounded strictly in your workspace data; no external LLM key required).", ""];
      if (!state.feedback.length) {
        lines.push("There is no feedback data yet. Load the demo workspace or upload a CSV first.");
      } else if (/before|after|improve|work|compare|payment/.test(ql) && comp.has_comparison) {
        lines.push(`Direct Answer:\nFor ${comp.category}, negative complaints changed from ${comp.before_count}/${comp.before_total} (${comp.before_negative_pct}%) to ${comp.after_count}/${comp.after_total} (${comp.after_negative_pct}%). Average sentiment moved from ${comp.before_avg_sentiment} to ${comp.after_avg_sentiment} (${comp.outcome}).`);
      } else {
        const top3 = ov.recurring_issues.slice(0, 3).map((i) => `${i.theme} (${i.count})`).join(", ") || "none yet";
        lines.push(`Direct Answer:\nOut of ${ov.kpis.total_feedback} feedback items, ${ov.kpis.negative_pct}% are negative, ${ov.kpis.positive_pct}% positive, and ${ov.kpis.neutral_pct}% neutral (${ov.kpis.critical_issues} critical). Top recurring issues: ${top3}.`);
      }
      if (matching.length) {
        lines.push("", "Supporting Evidence:", ...matching.slice(0, 4).map((m) => `• [${m.code}] (${m.sentiment}, ${m.severity}, ${m.category}): ${m.text.slice(0, 140)}`));
      }
      if (state.decisions.length) {
        lines.push("", "Related Decisions:", ...state.decisions.slice(0, 2).map((d) => `• [${d.code}] ${d.related_issue} — ${d.status} (${d.evaluation_status})`));
      }
      if (ov.recurring_issues.length) {
        lines.push("", `Recommended Next Step:\nPrioritize '${ov.recurring_issues[0].theme}' (${ov.recurring_issues[0].category}): ${ov.recurring_issues[0].recommendation}`);
      }
      return { answer: lines.join("\n"), engine: "local_fallback", model: "browser-heuristic-v1", evidence_codes: matching.map((m) => m.code), hindsight_recall: recall };
    }

    if (path === "/api/decisions" && method === "GET") return { decisions: [...state.decisions].sort((a, b) => b.decision_date.localeCompare(a.decision_date)) };
    if (path === "/api/decisions" && method === "POST") {
      if (!body.related_issue || !body.problem_description || !body.solution_description) throw new Error("Issue, problem, and solution are required.");
      const id = nextId(state.decisions);
      const dec = {
        id, code: codeFor("DEC", id),
        related_issue: body.related_issue.trim(),
        related_category: body.related_category || "Payments & Checkout",
        problem_description: body.problem_description.trim(),
        solution_description: body.solution_description.trim(),
        priority: body.priority || "High",
        status: body.status || "Proposed",
        evaluation_status: "Pending Evaluation",
        notes: (body.notes || "").trim(),
        decision_date: body.decision_date ? new Date(body.decision_date).toISOString() : new Date().toISOString(),
        is_demo: false, retained_in_hindsight: false, hindsight_status: "local_only",
        created_at: new Date().toISOString(),
      };
      state.decisions.push(dec);
      logMemory(state, { operation: "retain", category: "product_decision", title: `Decision ${dec.code}: ${dec.related_issue}`, content: dec.solution_description });
      saveState(state);
      return { decision: dec };
    }

    const decMatch = path.match(/^\/api\/decisions\/(\d+)(\/evaluate)?$/);
    if (decMatch) {
      const id = Number(decMatch[1]);
      const idx = state.decisions.findIndex((d) => d.id === id);
      if (idx === -1) throw new Error("Decision not found.");
      if (method === "PATCH") { Object.assign(state.decisions[idx], body); saveState(state); return { decision: state.decisions[idx] }; }
      if (method === "DELETE") { state.decisions.splice(idx, 1); saveState(state); return { deleted: true }; }
      if (method === "POST" && decMatch[2]) {
        const d = state.decisions[idx];
        const comp = computeComparison(state, d.related_category);
        const outcome = comp.has_comparison ? comp.outcome : "Insufficient Data";
        d.evaluation_status = outcome;
        if (comp.has_comparison) d.status = "Evaluated";
        const ev = { id: nextId(state.evaluations), decision_id: d.id, outcome, summary: comp.summary || comp.message, recommendation: comp.recommendation || "", created_at: new Date().toISOString() };
        state.evaluations.push(ev);
        logMemory(state, { operation: "reflect", category: "decision_evaluation", title: `Evaluation Reflect: ${d.code}`, content: comp.summary || comp.message });
        saveState(state);
        return { decision: d, evaluation: ev, comparison: comp };
      }
    }

    if (path === "/api/memory/overview" && method === "GET") {
      return {
        status: {
          configured: false,
          mode: "not_configured",
          bank_id: "local-browser-log",
          message: "Zero-API-Key Browser Edition active: Retain, Recall, and Reflect run locally in your browser (localStorage). For real Hindsight Cloud persistence across users, deploy the Flask app on Render with HINDSIGHT_API_KEY.",
          counts: {
            total: state.memory_events.length,
            retain: state.memory_events.filter((e) => e.operation === "retain").length,
            recall: state.memory_events.filter((e) => e.operation === "recall").length,
            reflect: state.memory_events.filter((e) => e.operation === "reflect").length,
            live_events: 0,
          },
        },
        events: state.memory_events.slice(0, 60),
        stored_decisions: state.decisions,
        evaluations: state.evaluations,
        comparison: computeComparison(state, "Payments & Checkout"),
      };
    }
    if (path === "/api/memory/retain" && method === "POST") return logMemory(state, { operation: "retain", title: body.title || "Manual Note", content: body.content || "" });
    if (path === "/api/memory/recall" && method === "POST") {
      const q = (body.query || "").toLowerCase();
      const hits = state.memory_events.filter((e) => `${e.title} ${e.content}`.toLowerCase().includes(q.split(" ")[0] || "")).slice(0, 5);
      return logMemory(state, { operation: "recall", title: `Recall: ${body.query}`, content: body.query, response_text: hits.length ? hits.map((h) => `- ${h.title}: ${h.content.slice(0, 120)}`).join("\n") : "No matching local memory entries." });
    }
    if (path === "/api/memory/reflect" && method === "POST") {
      const comp = computeComparison(state, "Payments & Checkout");
      return logMemory(state, { operation: "reflect", title: `Reflect: ${body.query}`, content: body.query, response_text: comp.has_comparison ? `${comp.summary}\nRecommendation: ${comp.recommendation}` : "Insufficient batch history for reflection." });
    }

    if (path === "/api/demo/load-batch1" && method === "POST") return seedStep1(state);
    if (path === "/api/demo/record-decision" && method === "POST") return seedStep2(state);
    if (path === "/api/demo/load-batch2-and-compare" && method === "POST") return seedStep3(state);
    if (path === "/api/demo/load-full" && method === "POST") { seedDemoFull(state); return { message: "Full clearly-labeled demo workspace loaded." }; }
    if (path === "/api/demo/reset" && method === "POST") {
      state.feedback = state.feedback.filter((f) => !f.is_demo);
      state.decisions = state.decisions.filter((d) => !d.is_demo);
      state.batches = state.batches.filter((b) => !b.is_demo);
      state.evaluations = [];
      saveState(state);
      return { message: "Demo records cleared. Your own uploaded or manual records were kept." };
    }

    throw new Error(`Unsupported endpoint: ${method} ${path}`);
  }

  return { handle };
})();
