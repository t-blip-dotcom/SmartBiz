"""Rule-based business insights. Every sentence is generated from stored figures; nothing is guessed.
Each rule needs a minimum amount of data, otherwise it stays silent rather than make unsupported claims."""
from decimal import Decimal

from . import analytics as A


def kes(v):
    return f"KSh {float(v):,.0f}"


def change(cur, prev):
    return None if not prev else (float(cur) - float(prev)) / float(prev) * 100


def build_insights(b, f, t):
    pf, pt = A.previous_period(f, t)
    cur, prev = A.summary(b, f, t), A.summary(b, pf, pt, outstanding=False)
    P, PP = A.period_label(f, t), A.period_label(pf, pt)
    services = A.service_table(b, f, t, pf, pt)
    emps = A.employee_table(b, f, t)
    cats = A.expenses_by_category(b, f, t)
    out = []

    def add(level, text):
        out.append({"level": level, "text": text})

    enough = cur["completed"] >= 5
    if not enough:
        add("info", f"Only {cur['completed']} completed service(s) were recorded in {P}. Insights become more "
                    f"reliable as you record more services, payments and expenses.")

    done = [s for s in services if s["completed"] > 0]
    if done and enough:
        top = max(done, key=lambda s: s["completed"])
        add("info", f"{top['name']} was your most frequently completed service in {P} "
                    f"({top['completed']} of {cur['completed']} completed services).")
        top_rev = done[0]
        if top_rev["name"] != top["name"]:
            add("info", f"{top_rev['name']} earned the most revenue in {P}: {kes(top_rev['revenue'])}.")
        qualified = [s for s in done if s["completed"] >= 3]
        if len(qualified) >= 2:
            best = max(qualified, key=lambda s: s["avg_revenue"])
            overall = sum(s["revenue"] for s in done) / sum(s["completed"] for s in done)
            if best["avg_revenue"] > overall * 1.05:
                add("info", f"{best['name']} generated more revenue per appointment ({kes(best['avg_revenue'])}) "
                            f"than your average of {kes(overall)} across all services.")
        for s in done:
            if s["trend"] == "declining":
                add("warning", f"Demand for {s['name']} is declining: {s['completed']} completed in {P} compared "
                               f"with {s['previous_completed']} in {PP}.")
            elif s["trend"] == "increasing":
                add("positive", f"Demand for {s['name']} is increasing: {s['completed']} completed in {P} compared "
                                f"with {s['previous_completed']} in {PP}.")

    c = change(cur["expenses"], prev["expenses"])
    if c is not None and abs(c) >= 10 and cur["expenses"] > 0:
        word = "increased" if c > 0 else "decreased"
        add("warning" if c > 0 else "positive",
            f"Your recorded expenses {word} by {abs(c):.0f}% in {P} ({kes(cur['expenses'])}) compared with {PP} "
            f"({kes(prev['expenses'])}).")
    if cats and cur["expenses"] > 0 and cats[0]["value"] / float(cur["expenses"]) >= 0.4:
        add("info", f"{cats[0]['name']} is your largest expense in {P}: {kes(cats[0]['value'])} "
                    f"({cats[0]['value'] / float(cur['expenses']) * 100:.0f}% of recorded expenses).")

    if (prev["revenue"] or prev["expenses"]) and enough:
        pc = float(cur["profit"] - prev["profit"])
        if abs(pc) >= 1:
            add("positive" if pc > 0 else "warning",
                f"Your estimated operating profit {'increased' if pc > 0 else 'decreased'} in {P} "
                f"({kes(cur['profit'])}) compared with {PP} ({kes(prev['profit'])}). "
                f"This only counts expenses you have recorded.")
        elif cur["profit"] < 0:
            add("warning", f"Recorded expenses are higher than revenue earned in {P}.")

    if cur["outstanding"] > 0:
        debts = A.debts_rows(b)
        add("warning", f"You currently have {kes(cur['outstanding'])} in outstanding client balances "
                       f"owed by {len(debts)} client(s). The largest balance is {kes(debts[0]['outstanding'])} "
                       f"({debts[0]['name']}).")

    fin_now = cur["completed"] + cur["cancelled"] + cur["no_show"]
    fin_prev = prev["completed"] + prev["cancelled"] + prev["no_show"]
    if fin_now >= 5 and fin_prev >= 5:
        r, rp = cur["cancelled"] / fin_now * 100, prev["cancelled"] / fin_prev * 100
        if abs(r - rp) >= 5:
            add("warning" if r > rp else "positive",
                f"Your appointment cancellation rate {'increased' if r > rp else 'decreased'} to {r:.0f}% in {P} "
                f"(from {rp:.0f}% in {PP}).")
    if fin_now >= 10 and cur["no_show"] / fin_now >= 0.15:
        add("warning", f"{cur['no_show'] / fin_now * 100:.0f}% of finished appointments in {P} were no-shows. "
                       f"Requiring a booking fee on more services may reduce this.")
    if cur["kept_booking_fees"] > 0:
        add("info", f"You kept {kes(cur['kept_booking_fees'])} in booking fees from cancelled and no-show "
                    f"appointments in {P}. This is shown separately and is not part of revenue from completed services.")

    if len([e for e in emps if e["completed"] >= 3]) >= 2:
        e = emps[0]
        add("info", f"{e['name']} generated the most revenue in {P}: {kes(e['revenue'])} from {e['completed']} services.")

    return {"period": {"from": f.isoformat(), "to": t.isoformat(), "label": P},
            "previous_period": {"from": pf.isoformat(), "to": pt.isoformat(), "label": PP},
            "summary": cur, "previous_summary": prev, "insights": out, "services": services, "employees": emps,
            "expenses_by_category": cats}
