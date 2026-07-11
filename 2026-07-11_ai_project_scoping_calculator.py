#!/usr/bin/env python3
"""
AI Agency Project Scoping Calculator
=====================================
A CLI tool for AI automation agency owners to scope, price, and 
generate professional project proposals for automation engagements.

Usage:
  python3 ai_project_scoping_calculator.py            # Interactive mode
  python3 ai_project_scoping_calculator.py --quick     # Quick estimate mode
  python3 ai_project_scoping_calculator.py --batch projects.csv  # Batch mode

Output: Markdown proposal document + pricing summary.

Zero external dependencies — uses only Python 3 stdlib.
"""

import argparse
import csv
import json
import math
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

# ──────────────────────────────────────────────────────────────────
# CONFIGURATION & BENCHMARKS
# ──────────────────────────────────────────────────────────────────

COMPLEXITY_LEVELS = {
    "simple": {
        "label": "Simple — Single workflow, existing tools",
        "hours_range": (8, 20),
        "complexity_factor": 1.0,
        "risk_buffer": 0.15,
    },
    "moderate": {
        "label": "Moderate — Multi-step, 2-3 integrations",
        "hours_range": (30, 60),
        "complexity_factor": 1.3,
        "risk_buffer": 0.20,
    },
    "complex": {
        "label": "Complex — Multi-system, custom logic, 3+ integrations",
        "hours_range": (60, 120),
        "complexity_factor": 1.6,
        "risk_buffer": 0.25,
    },
    "enterprise": {
        "label": "Enterprise — Full pipeline, 5+ integrations, custom dashboards",
        "hours_range": (120, 300),
        "complexity_factor": 2.0,
        "risk_buffer": 0.30,
    },
}

INDUSTRY_MULTIPLIERS = {
    "real_estate":         {"label": "Real Estate",         "mult": 0.9},
    "healthcare":          {"label": "Healthcare",          "mult": 1.4},
    "legal":               {"label": "Legal",               "mult": 1.5},
    "ecommerce":           {"label": "E-commerce / Retail", "mult": 1.1},
    "saas":                {"label": "SaaS / Technology",   "mult": 1.2},
    "agency":              {"label": "Digital Agency",      "mult": 1.0},
    "financial_services":  {"label": "Financial Services",  "mult": 1.4},
    "manufacturing":       {"label": "Manufacturing",       "mult": 1.1},
    "home_services":       {"label": "Home Services",       "mult": 0.8},
    "health_fitness":      {"label": "Health & Fitness",    "mult": 0.85},
    "hospitality":         {"label": "Hospitality / Travel", "mult": 0.9},
    "nonprofit":           {"label": "Non-Profit",          "mult": 0.75},
    "education":           {"label": "Education / Training", "mult": 0.85},
    "logistics":           {"label": "Logistics / Supply Chain", "mult": 1.3},
    "professional_services": {"label": "Professional Services", "mult": 1.0},
}

PRICING_MODELS = {
    "one_time":   {"label": "One-Time Project",     "monthly_premium": 0.0,  "min_months": 1},
    "monthly":    {"label": "Monthly Retainer",      "monthly_premium": 0.0,  "min_months": 6},
    "per_seat":   {"label": "Per-Seat / Month",      "monthly_premium": 0.2,  "min_months": 12},
    "tiered":     {"label": "Tiered (Setup + Monthly)", "monthly_premium": 0.15, "min_months": 6},
}

# Default hourly rate benchmarks by region
HOURLY_RATES = {
    "north_america": 150,
    "western_europe": 130,
    "eastern_europe": 65,
    "asia": 50,
    "australia": 140,
    "latin_america": 70,
    "africa": 45,
}

# Automation value benchmarking (annual savings per user)
VALUE_PER_USER = {
    "simple":    500,
    "moderate":  2500,
    "complex":   8000,
    "enterprise": 25000,
}


# ──────────────────────────────────────────────────────────────────
# DATA MODELS
# ──────────────────────────────────────────────────────────────────

@dataclass
class ProjectScope:
    project_name: str = "AI Automation Project"
    description: str = ""
    complexity: str = "moderate"
    industry: str = "agency"
    region: str = "north_america"
    estimated_users: int = 5
    monthly_hours_saved_per_user: float = 10.0
    pricing_model: str = "tiered"
    include_maintenance: bool = True
    maintenance_months: int = 6
    custom_hourly_rate: Optional[float] = None
    markup_percentage: float = 35.0  # profit margin target


@dataclass
class ScopingResult:
    project_name: str
    complexity_label: str
    industry_label: str
    pricing_model_label: str
    
    # Hours
    min_hours: float
    max_hours: float
    estimated_hours: float
    
    # Rates
    hourly_rate: float
    effective_rate: float
    
    # Costs
    base_cost: float
    risk_buffer_cost: float
    total_cost: float
    markup_amount: float
    
    # Price
    client_price: object = None  # float or str (when pricing model formats it)
    
    # Fields with defaults must come after all non-default fields
    estimated_users: int = 5
    pricing_model: str = "tiered"
    include_maintenance: bool = True
    maintenance_months: int = 6
    setup_fee: Optional[float] = None
    monthly_fee: Optional[float] = None
    per_seat_fee: Optional[float] = None
    
    # ROI for client
    annual_savings_per_user: float = 0
    total_annual_savings: float = 0
    client_roi_months: float = 0  # months to break even
    first_year_roi_pct: float = 0
    
    # Human-hours saved
    total_monthly_hours_saved: float = 0
    annual_hours_saved: float = 0
    yearly_labor_value: float = 0  # at $50/hr equivalent


# ──────────────────────────────────────────────────────────────────
# CALCULATION ENGINE
# ──────────────────────────────────────────────────────────────────

def calculate_scope(scope: ProjectScope) -> ScopingResult:
    """Core calculation engine."""
    
    complexity = COMPLEXITY_LEVELS[scope.complexity]
    industry = INDUSTRY_MULTIPLIERS[scope.industry]
    
    # Hour estimation
    min_h, max_h = complexity["hours_range"]
    base_hours = (min_h + max_h) / 2  # mid-point estimate
    base_hours *= industry["mult"]  # industry adjustment
    
    # Risk buffer
    risk_buffer = complexity["risk_buffer"]
    risk_hours = base_hours * risk_buffer
    total_hours = base_hours + risk_hours
    
    # Hourly rate
    hourly_rate = scope.custom_hourly_rate or HOURLY_RATES[scope.region]
    effective_rate = hourly_rate * (1 + scope.markup_percentage / 100)
    
    # Cost calculation
    base_cost = base_hours * hourly_rate
    risk_cost = risk_hours * hourly_rate
    total_cost = base_cost + risk_cost
    markup = total_cost * (scope.markup_percentage / 100)
    client_price = total_cost + markup
    
    # Pricing model specific
    pricing_info = PRICING_MODELS[scope.pricing_model]
    setup_fee = None
    monthly_fee = None
    per_seat_fee = None
    
    if scope.pricing_model == "one_time":
        pass  # client_price is the total
    
    elif scope.pricing_model == "monthly":
        monthly_fee = round(client_price / scope.maintenance_months, -1)  # round to nearest 10
        monthly_fee = max(monthly_fee, 497)  # minimum $497/mo
        setup_fee = round(client_price * 0.3, -1)  # 30% setup
        client_price = f"${setup_fee} setup + ${monthly_fee}/mo × {scope.maintenance_months}mo"
    
    elif scope.pricing_model == "per_seat":
        annual_total = client_price
        per_seat_fee = round((annual_total / scope.maintenance_months) / scope.estimated_users, -1)
        per_seat_fee = max(per_seat_fee, 47)  # min $47/seat/mo
        monthly_total = per_seat_fee * scope.estimated_users
        setup_fee = round(monthly_total * 2, -1)  # 2x setup
        client_price = f"${setup_fee} setup + ${per_seat_fee}/seat/mo × {scope.estimated_users} users"
    
    elif scope.pricing_model == "tiered":
        setup_fee = round(client_price * 0.4, -1)  # 40% setup
        monthly_fee = round(client_price * 0.6 / scope.maintenance_months, -1)
        monthly_fee = max(monthly_fee, 297)  # min $297/mo
        total_contract = setup_fee + (monthly_fee * scope.maintenance_months)
        client_price = f"${setup_fee} setup + ${monthly_fee}/mo × {scope.maintenance_months}mo (${total_contract:,} total)"
    
    # Client ROI calculations
    annual_savings_per_user = VALUE_PER_USER[scope.complexity]
    total_monthly_hours_saved = scope.estimated_users * scope.monthly_hours_saved_per_user
    annual_hours_saved = total_monthly_hours_saved * 12
    yearly_labor_value = annual_hours_saved * 50  # $50/hr equivalent
    
    # Extract numeric total for ROI math
    if isinstance(client_price, str):
        # Parse the total from the tiered model
        import re
        match = re.search(r'\$?([\d,]+\.?\d*)\s*total', client_price)
        if match:
            numeric_price = float(match.group(1).replace(',', ''))
        else:
            numeric_price = round(base_cost + risk_cost + markup, 0)
    else:
        numeric_price = client_price
    
    total_annual_savings = scope.estimated_users * annual_savings_per_user
    if numeric_price > 0:
        client_roi_months = round((numeric_price / total_annual_savings) * 12, 1) if total_annual_savings > 0 else 0
        first_year_roi = ((total_annual_savings - numeric_price) / numeric_price) * 100
    else:
        client_roi_months = 0
        first_year_roi = 0
    
    return ScopingResult(
        project_name=scope.project_name,
        complexity_label=complexity["label"],
        industry_label=industry["label"],
        pricing_model_label=pricing_info["label"],
        pricing_model=scope.pricing_model,
        include_maintenance=scope.include_maintenance,
        maintenance_months=scope.maintenance_months,
        estimated_users=scope.estimated_users,
        min_hours=round(min_h * industry["mult"], 1),
        max_hours=round(max_h * industry["mult"], 1),
        estimated_hours=round(total_hours, 1),
        hourly_rate=hourly_rate,
        effective_rate=round(effective_rate, 2),
        base_cost=round(base_cost, 2),
        risk_buffer_cost=round(risk_cost, 2),
        total_cost=round(total_cost, 2),
        markup_amount=round(markup, 2),
        client_price=client_price,
        setup_fee=setup_fee,
        monthly_fee=monthly_fee,
        per_seat_fee=per_seat_fee,
        annual_savings_per_user=annual_savings_per_user,
        total_annual_savings=round(total_annual_savings, 2),
        client_roi_months=client_roi_months,
        first_year_roi_pct=round(first_year_roi, 1),
        total_monthly_hours_saved=total_monthly_hours_saved,
        annual_hours_saved=round(annual_hours_saved, 1),
        yearly_labor_value=round(yearly_labor_value, 2),
    )


# ──────────────────────────────────────────────────────────────────
# OUTPUT — MARKDOWN PROPOSAL GENERATOR
# ──────────────────────────────────────────────────────────────────

def generate_proposal_markdown(result: ScopingResult, is_summary: bool = False) -> str:
    """Generate a professional markdown proposal document."""
    
    today = datetime.now().strftime("%B %d, %Y")
    
    lines = []
    lines.append(f"# {result.project_name}")
    lines.append(f"**Automation Project Scope & Pricing Proposal**")
    lines.append(f"*Generated: {today}*")
    lines.append("")
    
    # Executive Summary
    lines.append("## Executive Summary")
    lines.append("")
    lines.append(f"| Metric | Value |")
    lines.append(f"|--------|-------|")
    lines.append(f"| **Complexity** | {result.complexity_label} |")
    lines.append(f"| **Industry** | {result.industry_label} |")
    lines.append(f"| **Pricing Model** | {result.pricing_model_label} |")
    lines.append(f"| **Estimated Hours** | {result.estimated_hours} hrs ({result.min_hours}–{result.max_hours} range) |")
    lines.append(f"| **Hourly Rate** | ${result.hourly_rate:,.2f}/hr |")
    lines.append(f"| **Effective Rate (with markup)** | ${result.effective_rate:,.2f}/hr |")
    lines.append(f"| **Client Price** | {result.client_price} |")
    lines.append("")
    
    # For your pricing (your cost)
    lines.append("## Cost Breakdown (Your Side)")
    lines.append("")
    lines.append(f"| Line Item | Amount |")
    lines.append(f"|-----------+--------|")
    lines.append(f"| Base Hours ({result.base_cost / result.hourly_rate:.1f} hrs × ${result.hourly_rate:,.0f}/hr) | ${result.base_cost:,.2f} |")
    lines.append(f"| Risk Buffer ({result.estimated_hours - result.base_cost / result.hourly_rate:.1f} hrs) | ${result.risk_buffer_cost:,.2f} |")
    lines.append(f"| **Total Cost** | **${result.total_cost:,.2f}** |")
    lines.append(f"| Markup ({((result.markup_amount / result.total_cost) * 100):.0f}%) | ${result.markup_amount:,.2f} |")
    lines.append(f"| **Charge Client** | **{result.client_price}** |")
    lines.append("")
    
    if result.setup_fee:
        lines.append(f"**Setup Fee:** ${result.setup_fee:,}")
    if result.monthly_fee:
        lines.append(f"**Monthly Retainer:** ${result.monthly_fee:,}/mo")
    if result.per_seat_fee:
        lines.append(f"**Per-Seat Fee:** ${result.per_seat_fee:,}/seat/mo")
    if result.setup_fee or result.monthly_fee or result.per_seat_fee:
        lines.append("")
    
    # Client ROI
    lines.append("## Client ROI Analysis")
    lines.append("")
    lines.append(f"| Metric | Value |")
    lines.append(f"|--------|-------|")
    lines.append(f"| Team Size | {result.total_monthly_hours_saved / 10:.0f} users (est.) |")
    lines.append(f"| Monthly Hours Saved (total) | {result.total_monthly_hours_saved:,.1f} hrs |")
    lines.append(f"| Annual Hours Saved | {result.annual_hours_saved:,.1f} hrs |")
    lines.append(f"| Annual Labor Value (at $50/hr) | ${result.yearly_labor_value:,.2f} |")
    lines.append(f"| Annual Automation Savings (benchmark) | ${result.total_annual_savings:,.2f} |")
    lines.append(f"| Client Break-Even | {result.client_roi_months} months |")
    lines.append(f"| First-Year ROI | {result.first_year_roi_pct}% |")
    lines.append("")
    
    if result.client_roi_months <= 6:
        lines.append("> ✅ **Strong ROI** — Client breaks even within 6 months.")
    elif result.client_roi_months <= 12:
        lines.append("> 👍 **Good ROI** — Client breaks even within the first year.")
    else:
        lines.append("> ⚠️ **Longer payback** — Consider a smaller scope or value-based pricing.")
    lines.append("")
    
    # Pricing Recommendations
    lines.append("## Pricing Recommendations")
    lines.append("")
    lines.append(f"**Recommended Model:** {result.pricing_model_label}")
    lines.append("")
    
    alternatives = []
    if result.pricing_model != "one_time":
        alt_hours = result.estimated_hours
        alt_cost = alt_hours * result.hourly_rate * (1 + 0.35)  # include markup
        alternatives.append(f"- **One-Time:** ${alt_cost:,.0f} flat fee")
    if result.pricing_model != "monthly":
        alt_mo = round(result.total_cost * (1 + 0.35) / 6, -1)
        alt_mo = max(alt_mo, 497)
        alt_setup = round(result.total_cost * 0.3, -1)
        alternatives.append(f"- **Monthly Retainer:** ${alt_setup:,} setup + ${alt_mo:,}/mo × 6mo")
    if result.pricing_model != "per_seat":
        alt_seat = max(round(result.total_cost / (result.estimated_users * 12), -1), 47)
        alternatives.append(f"- **Per-Seat:** ${result.estimated_users * alt_seat:,}/mo total (${alt_seat:,}/seat/mo)")
    
    if alternatives:
        lines.append("**Alternative pricing models to offer:**")
        lines.extend(alternatives)
        lines.append("")
    
    # Scope of Work (template)
    lines.append("## Scope of Work (Template)")
    lines.append("")
    lines.append("### Deliverables")
    lines.append("")
    lines.append("1. **Discovery & Audit** — Review current workflows, identify automation opportunities")
    lines.append("2. **Solution Design** — Architecture, tool selection, integration mapping")
    lines.append("3. **Development & Configuration** — Build automation workflows")
    lines.append("4. **Testing & QA** — Validate all workflows, handle edge cases")
    lines.append("5. **Deployment & Training** — Go-live support, team training session")
    lines.append("6. **Documentation** — SOPs, runbooks, troubleshooting guides")
    if result.include_maintenance:
        lines.append(f"7. **Maintenance ({result.maintenance_months} months)** — Ongoing monitoring, updates, support")
    lines.append("")
    
    # Assumptions
    lines.append("## Assumptions & Exclusions")
    lines.append("")
    lines.append("- Client provides necessary API keys and access credentials")
    lines.append("- Third-party software subscriptions (if needed) are not included")
    lines.append("- Scope changes exceeding 15% will require a change order")
    lines.append("- Response time for client feedback: ≤ 48 business hours")
    lines.append("- This estimate assumes clean data and well-documented existing processes")
    lines.append("")
    
    lines.append("---")
    lines.append(f"*Generated by [AI Agency Project Scoping Calculator](https://tennie321.github.io/ai-pitch-deck-builder/) — part of the AI Revenue Toolkit bundle ($37)*")
    
    return "\n".join(lines)


# ──────────────────────────────────────────────────────────────────
# INTERACTIVE MODE
# ──────────────────────────────────────────────────────────────────

def run_interactive() -> ScopingResult:
    """Interactive prompt-based project scoping."""
    
    print("\n" + "=" * 65)
    print("  🤖 AI AGENCY PROJECT SCOPING CALCULATOR")
    print("=" * 65)
    print("  Scope, price, and generate AI automation proposals.\n")
    
    scope = ProjectScope()
    
    # Project name
    scope.project_name = input("  Project name [AI Automation Project]: ").strip() or "AI Automation Project"
    
    # Complexity
    print("\n  Select complexity level:")
    for key, val in COMPLEXITY_LEVELS.items():
        print(f"    [{key[0].upper()}] {val['label']}")
    comp_map = {"S": "simple", "M": "moderate", "C": "complex", "E": "enterprise"}
    comp_choice = input(f"  Choice [{', '.join(comp_map.keys())}] [M]: ").strip().upper() or "M"
    scope.complexity = comp_map.get(comp_choice, "moderate")
    
    # Industry
    print("\n  Select industry:")
    ind_keys = list(INDUSTRY_MULTIPLIERS.keys())
    for i, key in enumerate(ind_keys, 1):
        print(f"    [{i:2d}] {INDUSTRY_MULTIPLIERS[key]['label']}")
    try:
        ind_choice = int(input(f"  Number [9 - Home Services]: ") or "9")
        scope.industry = ind_keys[ind_choice - 1] if 1 <= ind_choice <= len(ind_keys) else "home_services"
    except (ValueError, IndexError):
        scope.industry = "home_services"
    
    # Region
    print("\n  Select your region (for hourly rate benchmarking):")
    reg_keys = list(HOURLY_RATES.keys())
    for i, key in enumerate(reg_keys, 1):
        print(f"    [{i:2d}] {key.replace('_', ' ').title()} — ${HOURLY_RATES[key]}/hr")
    try:
        reg_choice = int(input(f"  Number [1 - North America]: ") or "1")
        scope.region = reg_keys[reg_choice - 1] if 1 <= reg_choice <= len(reg_keys) else "north_america"
    except (ValueError, IndexError):
        scope.region = "north_america"
    
    # Users
    try:
        scope.estimated_users = int(input("\n  Approximate number of users [5]: ") or "5")
    except ValueError:
        scope.estimated_users = 5
    
    # Hours saved per user
    try:
        scope.monthly_hours_saved_per_user = float(input("  Avg monthly hours saved per user [10]: ") or "10")
    except ValueError:
        scope.monthly_hours_saved_per_user = 10
    
    # Pricing model
    print("\n  Pricing model:")
    pm_keys = list(PRICING_MODELS.keys())
    for i, key in enumerate(pm_keys, 1):
        print(f"    [{i}] {PRICING_MODELS[key]['label']}")
    try:
        pm_choice = int(input(f"  Number [4 - Tiered]: ") or "4")
        scope.pricing_model = pm_keys[pm_choice - 1] if 1 <= pm_choice <= len(pm_keys) else "tiered"
    except (ValueError, IndexError):
        scope.pricing_model = "tiered"
    
    # Monthly commitment
    if scope.pricing_model != "one_time":
        try:
            scope.maintenance_months = int(input("  Contract length in months [6]: ") or "6")
        except ValueError:
            scope.maintenance_months = 6
    
    # Custom hourly rate
    try:
        custom = input(f"\n  Custom hourly rate (enter number, or blank for ${HOURLY_RATES[scope.region]}/hr): ").strip()
        if custom:
            scope.custom_hourly_rate = float(custom)
    except ValueError:
        pass
    
    # Markup
    try:
        scope.markup_percentage = float(input("  Target markup % [35]: ") or "35")
    except ValueError:
        scope.markup_percentage = 35
    
    result = calculate_scope(scope)
    
    print("\n" + "=" * 65)
    print("  📊 SCOPING RESULTS")
    print("=" * 65)
    print(f"  Project:         {result.project_name}")
    print(f"  Complexity:      {result.complexity_label}")
    print(f"  Industry:        {result.industry_label}")
    print(f"  Estimated Hours: {result.estimated_hours} hrs ({result.min_hours}–{result.max_hours})")
    print(f"  Your Cost:       ${result.total_cost:,.2f}")
    print(f"  Charge Client:   {result.client_price}")
    print(f"  Client 1Y ROI:   {result.first_year_roi_pct}%")
    if result.setup_fee:
        print(f"  Setup Fee:       ${result.setup_fee:,}")
    if result.monthly_fee:
        print(f"  Monthly:         ${result.monthly_fee:,}/mo")
    if result.per_seat_fee:
        print(f"  Per Seat:        ${result.per_seat_fee:,}/seat/mo")
    print("=" * 65)
    
    return result


def run_quick(project_name: str = "Quick Estimate") -> ScopingResult:
    """Quick mode with sensible defaults."""
    print(f"\n  🚀 Quick Estimate for: {project_name}\n")
    scope = ProjectScope(project_name=project_name)
    result = calculate_scope(scope)
    print(f"  Complexity:      {result.complexity_label}")
    print(f"  Hours:           {result.estimated_hours} hrs")
    print(f"  Your Cost:       ${result.total_cost:,.2f}")
    print(f"  Client Price:    {result.client_price}")
    print(f"  Client ROI:      {result.first_year_roi_pct}% Year 1")
    return result


def run_batch(csv_path: str):
    """Batch process multiple projects from a CSV file."""
    print(f"\n  📋 Batch Processing: {csv_path}\n")
    
    if not os.path.exists(csv_path):
        print(f"  ❌ File not found: {csv_path}")
        return
    
    with open(csv_path, "r") as f:
        reader = csv.DictReader(f)
        results = []
        for row in reader:
            scope = ProjectScope(
                project_name=row.get("project_name", "Batch Project"),
                complexity=row.get("complexity", "moderate"),
                industry=row.get("industry", "agency"),
                region=row.get("region", "north_america"),
                estimated_users=int(row.get("estimated_users", 5)),
                monthly_hours_saved_per_user=float(row.get("monthly_hours_saved", 10)),
                pricing_model=row.get("pricing_model", "tiered"),
                maintenance_months=int(row.get("maintenance_months", 6)),
                markup_percentage=float(row.get("markup_pct", 35)),
            )
            result = calculate_scope(scope)
            results.append(result)
            print(f"  ✅ {result.project_name}: ${result.total_cost:,.2f} cost → {result.client_price}")
        
        # Summary
        if results:
            total_revenue = sum(
                (float(r.client_price.split("total")[-1].replace("$","").replace(",","").strip().split()[0]) 
                 if isinstance(r.client_price, str) and "total" in r.client_price
                 else float(str(r.client_price).replace("$","").replace(",","")))
                for r in results
            )
            print(f"\n  📊 {len(results)} projects — Est. Total Revenue: ${total_revenue:,.2f}")
    
    return results


# ──────────────────────────────────────────────────────────────────
# CLI INTERFACE
# ──────────────────────────────────────────────────────────────────

def main():
    parser = argparse.ArgumentParser(
        description="AI Agency Project Scoping Calculator — scope, price, and generate proposals",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python3 ai_project_scoping_calculator.py                  # Interactive mode
  python3 ai_project_scoping_calculator.py --quick          # Quick estimate
  python3 ai_project_scoping_calculator.py --quick --name "CRM Automation"
  python3 ai_project_scoping_calculator.py --batch projects.csv
  python3 ai_project_scoping_calculator.py --quick --name "Lead Gen Pipeline" --save proposal.md
        """
    )
    
    parser.add_argument("--quick", "-q", action="store_true", help="Quick estimate mode (sensible defaults)")
    parser.add_argument("--batch", "-b", type=str, help="Batch process CSV file")
    parser.add_argument("--name", "-n", type=str, default="AI Automation Project", help="Project name (quick mode)")
    parser.add_argument("--save", "-s", type=str, help="Save proposal markdown to file")
    parser.add_argument("--json", "-j", type=str, help="Export results as JSON to file")
    parser.add_argument("--version", "-v", action="version", version="AI Project Scoping Calculator v1.0")
    
    args = parser.parse_args()
    
    result = None
    results = None
    
    if args.batch:
        run_batch(args.batch)
        return
    
    if args.quick:
        result = run_quick(args.name)
    else:
        result = run_interactive()
    
    if result:
        # Generate markdown
        md_content = generate_proposal_markdown(result)
        
        # Save to file if requested
        output_file = args.save
        if not output_file:
            safe_name = result.project_name.lower().replace(" ", "-").replace("/", "-")
            output_file = f"{safe_name}_proposal.md"
        
        # Also always save dated copy
        dated_file = f"2026-07-11_{safe_name}_proposal.md"
        
        with open(dated_file, "w") as f:
            f.write(md_content)
        
        # Also save dated version to products dir
        products_dir = os.path.expanduser("~/productivity-work/products")
        products_path = os.path.join(products_dir, dated_file)
        with open(products_path, "w") as f:
            f.write(md_content)
        
        print(f"\n  💾 Saved proposal to: {dated_file}")
        print(f"  💾 Also saved to: {products_path}")
        
        if args.json:
            json_data = {
                "project": result.project_name,
                "estimated_hours": result.estimated_hours,
                "total_cost": result.total_cost,
                "client_price": str(result.client_price),
                "setup_fee": result.setup_fee,
                "monthly_fee": result.monthly_fee,
                "per_seat_fee": result.per_seat_fee,
                "client_roi_months": result.client_roi_months,
                "first_year_roi_pct": result.first_year_roi_pct,
            }
            with open(args.json, "w") as f:
                json.dump(json_data, f, indent=2)
            print(f"  💾 JSON export: {args.json}")


# ──────────────────────────────────────────────────────────────────
# ENTRY POINT
# ──────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    main()