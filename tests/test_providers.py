"""Run: python3 -I tests/test_providers.py   (pure arithmetic on the catalog; no network)"""
import json
import datetime
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import providers as P

failed = 0


def check(name, cond, extra=""):
    global failed
    print(("PASS " if cond else "FAIL ") + name + ("" if cond else "  " + str(extra)))
    if not cond:
        failed += 1


def cost(pid, mid, i, o, cr=0, cw=0, when=None):
    return P.compute_cost(pid, mid, {"input": i, "output": o, "cache_read": cr, "cache_write": cw}, when)


approx = lambda a, b: abs(a - b) < 6e-7      # compute_cost rounds to 6 decimals
D = datetime.date

# new catalog: [in, cache write, cache read, out]
for mid, want in {"claude-fable-5-2": (8, 16, 0.20, 40), "claude-fable-5-1": (10, 20, 0.25, 50), "claude-opus-5-6": (4, 8, 0.20, 20),
                  "claude-sonnet-5-6": (2, 4, 0.10, 10), "claude-opus-5-5": (4, 8, 0.20, 20), "claude-sonnet-5-5": (2, 4, 0.10, 10)}.items():
    p = P._price("anthropic", mid)
    check(f"{mid} prices", (p["in"], p["cache_write"], p["cache_read"], p["out"]) == want, p)
# legacy Anthropic prices as published
for mid, want in {"claude-opus-5": (5, 10, 0.50, 25), "claude-opus-4-8": (5, 10, 0.50, 25), "claude-sonnet-5": (2, 4, 0.20, 10),
                  "claude-sonnet-4-6": (3, 6, 0.30, 15), "claude-haiku-4-5-20251001": (1, 2, 0.10, 5)}.items():
    p = P._price("anthropic", mid)
    check(f"legacy {mid} prices", (p["in"], p["cache_write"], p["cache_read"], p["out"]) == want and P.PROVIDERS["anthropic"]["models"][mid]["legacy"], p)

# Haiku 5.5: the threshold is the request's whole input, cache included, and the higher rate applies to everything
check("haiku 5.5 at 100k input is the low tier", approx(cost("anthropic", "claude-haiku-5-5", 100_000, 2000), 100_000 * 0.10 / 1e6 + 2000 * 0.50 / 1e6))
check("haiku 5.5 over 100k is the high tier for input AND output", approx(cost("anthropic", "claude-haiku-5-5", 120_000, 2000), 120_000 * 0.50 / 1e6 + 2000 * 2.50 / 1e6))
check("haiku 5.5 threshold counts cache tokens", approx(cost("anthropic", "claude-haiku-5-5", 20_000, 0, cr=100_000), 20_000 * 0.50 / 1e6 + 100_000 * 0.05 / 1e6))
check("haiku 5.5 high tier cache write", approx(cost("anthropic", "claude-haiku-5-5", 1000, 0, cw=120_000), 1000 * 0.50 / 1e6 + 120_000 * 1.00 / 1e6))

# OpenAI long context
for mid, base, long_ in (("gpt-6.3-astra", (8, 40), (16, 60)), ("gpt-6.2-sol", (2, 10), (4, 15)), ("gpt-6.1-terra", (1, 5), (2, 7.5)),
                         ("gpt-6-astra", (10, 50), (20, 75)), ("gpt-6.1-sol", (2, 10), (4, 15)), ("gpt-6-luna", (0.10, 0.50), (0.20, 0.75))):
    t = P.OPENAI_LONG_CONTEXT_OVER
    check(f"{mid} short context", approx(cost("openai", mid, t, 1000), (t * base[0] + 1000 * base[1]) / 1e6))
    check(f"{mid} long context", approx(cost("openai", mid, t + 1, 1000), ((t + 1) * long_[0] + 1000 * long_[1]) / 1e6))
check("openai long-context cached read price", approx(cost("openai", "gpt-6-astra", 1000, 0, cr=300_000), (1000 * 20 + 300_000 * 2.00) / 1e6))

# dated Google prices: the call date decides
a = lambda d: cost("google", "gemini-4-argon", 30_000, 2_000, when=d)
check("argon before 1 Dec 2026", approx(a(D(2026, 11, 30)), (30_000 * 2 + 2_000 * 10) / 1e6))
check("argon from 1 Dec 2026", approx(a(D(2026, 12, 1)), (30_000 * 4 + 2_000 * 20) / 1e6))
f = lambda d: cost("google", "gemini-3.8-flash", 30_000, 2_000, cr=10_000, when=d)
check("3.8 flash before 1 Jan 2027", approx(f(D(2026, 12, 31)), (30_000 * 0.75 + 2_000 * 3.75 + 10_000 * 0.075) / 1e6))
check("3.8 flash from 1 Jan 2027", approx(f(D(2027, 1, 1)), (30_000 * 1.5 + 2_000 * 7.5 + 10_000 * 0.15) / 1e6))
check("gemini 4 carbon price", approx(cost("google", "gemini-4-carbon", 30_000, 2_000, cr=10_000), (30_000 * 4 + 2_000 * 20 + 10_000 * 0.20) / 1e6))
check("gpt-6.3-astra cached read", approx(cost("openai", "gpt-6.3-astra", 1000, 0, cr=10_000), (1000 * 8 + 10_000 * 0.40) / 1e6))
check("flash-lite has no dated change", approx(cost("google", "gemini-3.5-flash-lite", 1000, 1000, when=D(2030, 1, 1)), (1000 * 0.30 + 1000 * 2.50) / 1e6))
check("today's price is used when no date is given", approx(cost("google", "gemini-4-argon", 1000, 1000), cost("google", "gemini-4-argon", 1000, 1000, when=datetime.date.today())))

# catalog flags
cat = {m["id"]: m for p in P.list_catalog() for m in p["models"]}
check("every old model is still in the catalog and marked legacy",
      all(cat[m]["legacy"] for m in ("claude-fable-5-1", "claude-opus-5-5", "gpt-6-astra", "gpt-6.1-sol", "gemini-4-argon", "claude-sonnet-5-5", "claude-opus-5", "claude-opus-4-8", "claude-sonnet-5", "claude-sonnet-4-6", "claude-haiku-4-5-20251001",
                                     "gpt-5.6-sol", "gpt-5.6-terra", "gpt-5.6-luna", "gpt-5.4-mini", "gemini-3.1-pro", "gemini-3.5-flash", "gemini-3-flash-lite")))
check("new models are not legacy", not any(cat[m]["legacy"] for m in ("claude-fable-5-2", "claude-opus-5-6", "claude-sonnet-5-6", "claude-haiku-5-5",
                                                                     "gpt-6.3-astra", "gpt-6.2-sol", "gpt-6.1-terra", "gemini-4-carbon",
                                                                     "gpt-6-luna", "gemini-3.8-flash", "gemini-3.5-flash-lite")))
check("the first current Google model is Gemini 4 Carbon (the Google default)",
      [m for m, v in P.PROVIDERS["google"]["models"].items() if not v.get("legacy")][0] == "gemini-4-carbon")
check("gpt-5.4 mini's label says when it shuts down", "11 Ocak 2027" in cat["gpt-5.4-mini"]["label"])
check("models that cannot run without thinking have effort_min low", [m for m in cat if cat[m]["effort_min"] == "low"] == ["claude-fable-5-2", "claude-opus-5-6", "claude-sonnet-5-6", "claude-fable-5-1", "claude-opus-5-5", "claude-sonnet-5-5",
                                                                                          "gemini-4-carbon", "gemini-4-argon"])
check("every new Claude model is adaptive", all(P.PROVIDERS["anthropic"]["models"][m].get("thinking_style") == "adaptive"
                                               for m in ("claude-fable-5-2", "claude-fable-5-1", "claude-opus-5-6", "claude-sonnet-5-6",
                                                         "claude-opus-5-5", "claude-sonnet-5-5", "claude-haiku-5-5")))
cur = [cat[m]["cost_level"] for m in cat if not cat[m]["legacy"]]
check("cost levels span 1..5 over the current catalog", min(cur) == 1 and max(cur) == 5 and all(1 <= v <= 5 for v in (c["cost_level"] for c in cat.values())), cur)
check("cost level is monotone in price", cat["claude-haiku-5-5"]["cost_level"] <= cat["claude-sonnet-5-6"]["cost_level"] <= cat["claude-opus-5-6"]["cost_level"] <= cat["claude-fable-5-2"]["cost_level"])

# request building for always-on thinking models (stub client, no network)
class O:
    def __init__(s, **k): s.__dict__.update(k)
seen = {}
class C:
    class messages:
        @staticmethod
        def create(**kw):
            seen.clear(); seen.update(kw)
            return O(content=[O(type="text", text="x")], stop_reason="end_turn",
                     usage=O(input_tokens=1, output_tokens=1, cache_read_input_tokens=0, cache_creation_input_tokens=0))
P._call_anthropic(C, "claude-opus-5-5", "s", "", "u", "off", 4096)
check("opus 5.5 effort off is sent as adaptive/low (thinking cannot be disabled)", seen["extra_body"] == {"thinking": {"type": "adaptive"}, "output_config": {"effort": "low"}}, seen["extra_body"])
check("thinking models get at least 16k max_tokens", seen["max_tokens"] == 16_000, seen["max_tokens"])
P._call_anthropic(C, "claude-opus-5-5", "s", "", "u", "high", 8192)
check("...and the thinking headroom on top of a large cap", seen["max_tokens"] == 8192 + P.EFFORT_BUDGETS["high"], seen["max_tokens"])
P._call_anthropic(C, "claude-haiku-5-5", "s", "", "u", "off", 4096)
check("haiku 5.5 can still run with thinking disabled", seen["extra_body"] == {"thinking": {"type": "disabled"}} and seen["max_tokens"] == 4096)
P._call_anthropic(C, "claude-opus-5", "s", "", "u", "off", 4096)
check("legacy opus 5 keeps thinking disabled at effort off", seen["extra_body"] == {"thinking": {"type": "disabled"}})

class C2:
    class messages:
        @staticmethod
        def create(**kw):
            return O(content=[O(type="text", text="x")], stop_reason="end_turn",
                     usage=O(input_tokens=400, output_tokens=200, cache_read_input_tokens=1500, cache_creation_input_tokens=0))
_, tk = P._call_anthropic(C2, "claude-opus-5-5", "s", "standing", "u", "low", 4096)
check("anthropic usage: input_tokens is the uncached part as reported, not minus the cache counts",
      (tk["input"], tk["cache_read"], tk["cache_write"]) == (400, 1500, 0), tk)
check("...so the uncached part is billed", abs(P.compute_cost("anthropic", "claude-opus-5-5", tk) - (400 * 4 + 1500 * 0.2 + 200 * 20) / 1e6) < 1e-9,
      P.compute_cost("anthropic", "claude-opus-5-5", tk))

# --- the current models (Opus 5.6, Sonnet 5.6, Fable 5.2): request body ---
import anthropic, httpx
for mid in ("claude-opus-5-6", "claude-sonnet-5-6", "claude-fable-5-2"):
    for ef, want in (("off", "low"), ("low", "low"), ("medium", "medium"), ("high", "high")):
        P._call_anthropic(C, mid, "s", "standing", "u", ef, 8192)
        body = {k: v for k, v in seen.items() if k != "extra_body"}
        flat = json.dumps(seen, default=str)
        check(f"{mid} {ef}: adaptive thinking, effort {want} sent explicitly",
              seen["extra_body"] == {"thinking": {"type": "adaptive"}, "output_config": {"effort": want}}, seen["extra_body"])
        check(f"{mid} {ef}: no disabled, no budget_tokens, no sampling params, no betas",
              not any(w in flat for w in ('"disabled"', "budget_tokens", "temperature", "top_p", "top_k", "betas", "extra_headers")), flat[:200])
        check(f"{mid} {ef}: one user message, no prefill", [m["role"] for m in seen["messages"]] == ["user"])
        check(f"{mid} {ef}: max_tokens at least 16k", seen["max_tokens"] >= 16_000, seen["max_tokens"])
        check(f"{mid} {ef}: an explicit timeout (no SDK refusal of a large non-streaming max_tokens)", seen.get("timeout") == P.ANTHROPIC_TIMEOUT)
b = P._anthropic_params("claude-opus-5-6", "s", "st", "u", "medium", 8192)
check("batch params carry the same body", b["thinking"] == {"type": "adaptive"} and b["output_config"] == {"effort": "medium"}
      and "temperature" not in b and b["max_tokens"] >= 16_000)

# --- response reading ---
U = lambda o=5: O(input_tokens=10, output_tokens=o, cache_read_input_tokens=0, cache_creation_input_tokens=0)
def stub(*resps):
    calls = []
    class S:
        class messages:
            @staticmethod
            def create(**kw):
                calls.append(kw)
                r = resps[min(len(calls), len(resps)) - 1]
                if isinstance(r, Exception):
                    raise r
                return r
    return S, calls
think = O(type="thinking", thinking="", signature="sig")
S, calls = stub(O(content=[think, O(type="text", text="Çeviri.")], stop_reason="end_turn", usage=U()))
t, tk = P._call_anthropic(S, "claude-opus-5-6", "s", "", "u", "medium", 4096)
check("thinking block first: the text block is read", t == "Çeviri." and len(calls) == 1, t)
S, calls = stub(O(content=[think], stop_reason="end_turn", usage=U(7)), O(content=[think, O(type="text", text="İkinci.")], stop_reason="end_turn", usage=U(9)))
t, tk = P._call_anthropic(S, "claude-opus-5-6", "s", "", "u", "medium", 4096)
check("no text block: asked once more", t == "İkinci." and len(calls) == 2, (t, len(calls)))
check("...and both calls are counted", tk["output"] == 16 and tk["input"] == 20, tk)
S, calls = stub(O(content=[think], stop_reason="end_turn", usage=U(7)))
try:
    P._call_anthropic(S, "claude-opus-5-6", "s", "", "u", "medium", 4096); r = None
except P.NoText as e:
    r = e
check("no text twice: an error, not an empty translation", r is not None and len(calls) == 2 and r.tokens["output"] == 14, r and r.tokens)
S, calls = stub(O(content=[], stop_reason="refusal", stop_details=O(category="cyber"), usage=U(0)))
try:
    P._call_anthropic(S, "claude-opus-5-6", "s", "", "u", "medium", 4096); r = None
except P.NoText as e:
    r = e
check("refusal: not asked again, said in Turkish with its category", r is not None and len(calls) == 1 and "reddetti" in str(r) and "cyber" in str(r), r)
S, calls = stub(O(content=[think], stop_reason="max_tokens", usage=U(16000)))
try:
    P._call_anthropic(S, "claude-opus-5-6", "s", "", "u", "medium", 4096); r = None
except P.NoText as e:
    r = e
check("cut off before any text: max_tokens named", r is not None and "max_tokens" in str(r), r)
S, calls = stub(O(content=[think, O(type="text", text="Yarım")], stop_reason="max_tokens", usage=U(16000)))
t, tk = P._call_anthropic(S, "claude-opus-5-6", "s", "", "u", "medium", 4096)
check("cut off with text: truncated flag still set", t == "Yarım" and tk.get("truncated"), tk)
req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
ret = anthropic.BadRequestError("This model requires a 30-day data retention configuration for your organization.",
                                response=httpx.Response(400, request=req), body=None)
S, calls = stub(ret)
try:
    P._call_anthropic(S, "claude-opus-5-6", "s", "", "u", "medium", 4096); r = None
except Exception as e:
    r = e
check("retention 400: the Turkish message", str(r) == "Bu model için hesabında 30 günlük veri saklama açık olmalı (Console › Workspace ayarları).", r)
other = anthropic.BadRequestError("max_tokens: too large", response=httpx.Response(400, request=req), body=None)
S, calls = stub(other)
try:
    P._call_anthropic(S, "claude-opus-5-6", "s", "", "u", "medium", 4096); r = None
except Exception as e:
    r = e
check("other 400s pass through unchanged", isinstance(r, anthropic.BadRequestError), r)

# call(): the cost of a no-text error rides on it
P._client_for = lambda p: stub(O(content=[think], stop_reason="end_turn", usage=U(1000)))[0]
try:
    P.call("anthropic", "claude-opus-5-6", "s", "", "u", effort="medium"); r = None
except P.NoText as e:
    r = e
check("call(): a no-text error carries the cost of both calls", r is not None and approx(r.cost, (20 * 4 + 2000 * 20) / 1e6), r and r.cost)

# batch results: a succeeded answer with no text is an error with its cost
class BR:
    class messages:
        class batches:
            @staticmethod
            def results(bid):
                return [O(custom_id="a", result=O(type="succeeded", message=O(content=[think], stop_reason="end_turn", usage=U(100), max_tokens=16000))),
                        O(custom_id="b", result=O(type="succeeded", message=O(content=[think, O(type="text", text="Tamam.")], stop_reason="end_turn", usage=U(100), max_tokens=16000)))]
P._client_for = lambda p: BR
res = {r[0]: r for r in P.batch_results("x", "claude-opus-5-6")}
check("batch: no text is an error with its (half) cost", res["a"][1] is None and res["a"][4] and res["a"][3] > 0 and res["a"][2], res["a"])
check("batch: a text answer as before", res["b"][1] == "Tamam." and res["b"][4] == "", res["b"])

# --- Gemini 4: thinking by level, implicit cache writes from 12 Jan 2027 ---
gseen = {}
def gstub(prompt=1000, cached=0, out=50, thoughts=20):
    class G:
        class models:
            @staticmethod
            def generate_content(**kw):
                gseen.clear(); gseen.update(kw)
                return O(text="Çeviri.", candidates=[O(finish_reason=O(name="STOP"))],
                         usage_metadata=O(prompt_token_count=prompt, cached_content_token_count=cached,
                                          candidates_token_count=out, thoughts_token_count=thoughts))
    return G
for ef, want in (("off", "LOW"), ("low", "LOW"), ("medium", "MEDIUM"), ("high", "HIGH")):
    P._call_google(gstub(), "gemini-4-carbon", "s", "st", "u", ef, 4096)
    tc = gseen["config"].thinking_config
    check(f"carbon {ef}: thinking_level {want} sent, no budget", tc is not None and str(getattr(tc.thinking_level, "value", tc.thinking_level)) == want
          and tc.thinking_budget is None, tc)
P._call_google(gstub(), "gemini-3.8-flash", "s", "st", "u", "off", 4096)
check("gemini 3.8 flash at off: no thinking config, as before", gseen["config"].thinking_config is None)
P._call_google(gstub(), "gemini-3.8-flash", "s", "st", "u", "medium", 4096)
check("gemini 3.8 flash: still a thinking budget", gseen["config"].thinking_config.thinking_budget == P.EFFORT_BUDGETS["medium"])
_, gt = P._call_google(gstub(1000, 600), "gemini-4-carbon", "s", "st", "u", "off", 4096)
check("carbon before 12 Jan 2027: no cache write counted", (gt["input"], gt["cache_read"], gt["cache_write"], gt["output"]) == (400, 600, 0, 70), gt)
info = P.PROVIDERS["google"]["models"]["gemini-4-carbon"]
info["implicit_cache_write_from"] = "2000-01-01"         # as if the date had come
_, gt2 = P._call_google(gstub(1000, 600), "gemini-4-carbon", "s", "st", "u", "off", 4096)
info["implicit_cache_write_from"] = P.GEMINI4_CACHE_WRITE_FROM
check("carbon from 12 Jan 2027: the uncached input is a cache write", (gt2["input"], gt2["cache_read"], gt2["cache_write"]) == (0, 600, 400), gt2)
check("...billed at 1.25x input ($5)", approx(P.compute_cost("google", "gemini-4-carbon", gt2), (400 * 5 + 600 * 0.20 + 70 * 20) / 1e6))
check("carbon's cache-write date is 12 Jan 2027", P.GEMINI4_CACHE_WRITE_FROM == "2027-01-12" and P._price("google", "gemini-4-carbon")["cache_write"] == 5.0)

print("FAILED %d" % failed if failed else "ALL PASS")
sys.exit(1 if failed else 0)
