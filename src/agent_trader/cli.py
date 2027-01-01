"""Commande `trader`. Texte en français dans un terminal, JSON sinon."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime

from . import learning, sprint
from .engine import Costs
from .errors import LabError, RefusedError, UsageError
from .lab import Lab, Request
from .model import INTERVAL_MS
from .paper import AGENTS, OWNERS
from .report import DECISIONS, LEVELS, MISSING, TRENDS
from .report import render as render_report
from .strategies import STRATEGIES

VERDICTS = {
    "above": "au-dessus d'« acheter et garder » dans au moins 90 % des tirages",
    "below": "en dessous d'« acheter et garder » dans au moins 90 % des tirages",
    "inconclusive": "écart non concluant avec « acheter et garder »",
}


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["mcp"]:
        from .mcp_server import serve

        parser = argparse.ArgumentParser(prog="trader mcp")
        parser.add_argument("--owner", choices=AGENTS, default="agent")
        serve(Lab(), parser.parse_args(argv[1:]).owner)
        return 0
    as_json = "--json" in argv or not sys.stdout.isatty()
    args = _parser().parse_args([item for item in argv if item != "--json"])
    try:
        payload, text = args.run(Lab(), args)
    except LabError as error:
        print(f"Erreur : {error}", file=sys.stderr)
        return error.exit_code
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    else:
        print(text)
    return 0


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="trader", description="Laboratoire de trading simulé.")
    parser.add_argument("--json", action="store_true", help="sortie JSON même dans un terminal")
    commands = parser.add_subparsers(required=True, metavar="commande")

    data = commands.add_parser("data", help="données de marché")
    data_commands = data.add_subparsers(required=True, metavar="action")
    for name, help_text, run in (
        ("sync", "télécharge ou complète les bougies", _sync),
        ("show", "décrit les données locales", _show),
    ):
        command = data_commands.add_parser(name, help=help_text)
        command.add_argument("symbol", type=str.upper)
        command.add_argument("--interval", choices=INTERVAL_MS, default="1d")
        command.set_defaults(run=run)
    command = data_commands.add_parser("check", help="compare les clôtures à celles de Kraken")
    command.add_argument("symbol", type=str.upper)
    command.set_defaults(run=_check)

    command = commands.add_parser("strategies", help="stratégies et paramètres")
    command.set_defaults(run=_strategies)

    command = commands.add_parser("backtest", help="teste une stratégie hors du coffre")
    _add_request(command)
    command.add_argument("--from", dest="start", type=_date, help="AAAA-MM-JJ, inclus")
    command.add_argument("--to", dest="end", type=_date, help="AAAA-MM-JJ, exclu")
    command.set_defaults(run=_backtest)

    command = commands.add_parser("analyze", help="état du marché avant le coffre")
    command.add_argument("symbol", type=str.upper)
    command.add_argument("--interval", choices=INTERVAL_MS, default="1d")
    command.add_argument("--to", dest="end", type=_date, help="AAAA-MM-JJ, exclu")
    command.set_defaults(run=_analyze)

    command = commands.add_parser("robustness", help="critique un run")
    command.add_argument("run_id")
    command.set_defaults(run=_robustness)

    blind = commands.add_parser("blind", help="marchés anonymes pour tester un agent")
    blind_commands = blind.add_subparsers(required=True, metavar="action")
    command = blind_commands.add_parser("create", help="cache un extrait d'un vrai marché")
    command.add_argument("--interval", choices=INTERVAL_MS, default="1d")
    command.set_defaults(run=_blind_create)
    command = blind_commands.add_parser("reveal", help="montre le marché caché")
    command.add_argument("name", type=str.upper)
    command.set_defaults(run=_blind_reveal)

    runs = commands.add_parser("runs", help="journal des essais")
    runs_commands = runs.add_subparsers(required=True, metavar="action")
    runs_commands.add_parser("list", help="tous les runs").set_defaults(run=_runs)
    command = runs_commands.add_parser("show", help="un run en détail")
    command.add_argument("run_id")
    command.set_defaults(run=_run)

    command = commands.add_parser("hypotheses", help="hypothèses des agents et conclusions")
    command.set_defaults(run=_hypotheses)

    reports = commands.add_parser("report", help="rapports de l'analyste")
    reports_commands = reports.add_subparsers(required=True, metavar="action")
    reports_commands.add_parser("list", help="tous les rapports").set_defaults(run=_reports)
    command = reports_commands.add_parser("show", help="un rapport en Markdown")
    command.add_argument("number", type=int)
    command.set_defaults(run=_report_show)

    paper = commands.add_parser("paper", help="compte fictif en direct")
    paper_commands = paper.add_subparsers(required=True, metavar="action")
    command = paper_commands.add_parser("start", help="ouvre un compte, dès la prochaine ouverture")
    command.add_argument("symbol", type=str.upper)
    command.add_argument("--capital", type=float, default=10.0)
    command.add_argument("--owner", choices=OWNERS, default="agent")
    command.set_defaults(run=_paper_start)
    command = paper_commands.add_parser("status", help="compte, références et prévisions")
    command.add_argument("--owner", choices=OWNERS, default="agent")
    command.set_defaults(run=_paper_status)
    command = paper_commands.add_parser("stop", help="arrête le compte actif")
    command.add_argument("--owner", choices=OWNERS, default="agent")
    command.set_defaults(run=_paper_stop)

    command = commands.add_parser("ui", help="interface dans le navigateur")
    command.add_argument("--port", type=int, default=8765)
    command.add_argument("--no-open", action="store_true", help="ne pas ouvrir le navigateur")
    command.set_defaults(run=_ui)

    sprints = commands.add_parser("sprint", help="défi court en direct, argent fictif")
    sprints_commands = sprints.add_subparsers(required=True, metavar="action")
    command = sprints_commands.add_parser("start", help="confie un défi à Claude Code")
    command.add_argument("--capital", type=float, default=10.0)
    command.add_argument("--goal", type=float, default=1.0, help="objectif, en pourcentage")
    command.add_argument("--minutes", type=int, default=60)
    command.add_argument("--model", choices=sprint.MODELS, default="sonnet")
    command.add_argument("--budget", type=float, default=2.0, help="dollars d'IA au plus")
    command.set_defaults(run=_sprint_start)
    sprints_commands.add_parser("list", help="tous les défis").set_defaults(run=_sprint_list)
    for name, help_text, run in (
        ("run", "exécute un défi déjà créé", _sprint_run),
        ("serve", "serveur MCP d'un défi, lancé par `run`", _sprint_serve),
    ):
        command = sprints_commands.add_parser(name, help=help_text)
        command.add_argument("number", type=int)
        command.set_defaults(run=run)

    lessons = commands.add_parser("lessons", help="leçons apprises par l'agent")
    lessons_commands = lessons.add_subparsers(required=True, metavar="action")
    lessons_commands.add_parser("list", help="toutes les leçons").set_defaults(run=_lessons_list)
    command = lessons_commands.add_parser("refuse", help="refuse une leçon, pour de bon")
    command.add_argument("number", type=int)
    command.set_defaults(run=_lessons_refuse)

    commands.add_parser("mcp", help="serveur MCP en stdio, lancé par un agent")

    vault = commands.add_parser("vault", help="période gardée secrète")
    vault_commands = vault.add_subparsers(required=True, metavar="action")
    vault_commands.add_parser("status", help="état du coffre").set_defaults(run=_vault_status)
    command = vault_commands.add_parser("open", help="ouvre le coffre, une seule fois")
    _add_request(command)
    command.set_defaults(run=_vault_open, start=None, end=None)
    return parser


def _add_request(command: argparse.ArgumentParser) -> None:
    command.add_argument("symbol", type=str.upper)
    command.add_argument("--strategy", choices=STRATEGIES, required=True)
    command.add_argument("--set", dest="params", action="append", default=[], metavar="NOM=VALEUR")
    command.add_argument("--interval", choices=INTERVAL_MS, default="1d")
    command.add_argument("--capital", type=float, default=10.0)
    command.add_argument("--fee", type=float, default=Costs.fee_rate, help="frais par ordre")
    command.add_argument("--half-spread", type=float, default=Costs.half_spread)
    command.add_argument("--slippage", type=float, default=Costs.slippage)
    command.add_argument("--seed", type=int, default=42, help="graine de la comparaison")


def _date(text: str) -> int:
    try:
        return int(datetime.strptime(text, "%Y-%m-%d").replace(tzinfo=UTC).timestamp() * 1000)
    except ValueError:
        raise argparse.ArgumentTypeError(f"date invalide : {text} (AAAA-MM-JJ)") from None


def _request(args: argparse.Namespace) -> Request:
    params = {}
    for item in args.params:
        name, _, value = item.partition("=")
        try:
            params[name] = float(value)
        except ValueError:
            raise UsageError(f"--set attend NOM=VALEUR, reçu : {item}") from None
    if args.seed < 0:
        raise UsageError("La graine doit être positive ou nulle")
    costs = Costs(args.fee, args.half_spread, args.slippage)
    return Request(
        args.symbol,
        args.strategy,
        params,
        args.interval,
        args.capital,
        costs,
        args.start,
        args.end,
        args.seed,
    )


def _sync(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    payload = lab.sync(args.symbol, args.interval)
    return payload, f"{payload['added']} bougies ajoutées\n{_describe(payload)}"


def _show(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    payload = lab.describe(args.symbol, args.interval)
    return payload, _describe(payload)


def _describe(data: dict) -> str:
    lines = [
        f"{data['symbol']} {data['interval']} : {data['candles']} bougies, "
        f"du {_day(data['start'])} au {_day(data['end'])}",
        f"Trous : {data['gaps']} ({data['missing_candles']} bougies manquantes)",
        f"Ordre minimum : {data['min_notional']:g} ; pas de quantité : {data['lot_step']:g}",
        f"Empreinte : {data['fingerprint']}",
    ]
    return "\n".join(lines)


def _check(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    data = lab.check(args.symbol)
    return data, (
        f"{data['symbol']} contre Kraken, {data['common_candles']} jours communs\n"
        f"Écart médian : {data['median_difference']:.3%} ; "
        f"maximum : {data['max_difference']:.3%} le {_day(data['max_difference_at'])}"
    )


def _strategies(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    payload = [
        {
            "name": spec.name,
            "description": spec.description,
            "params": [vars(param) for param in spec.params],
        }
        for spec in STRATEGIES.values()
    ]
    lines = []
    for spec in STRATEGIES.values():
        lines.append(f"{spec.name:<10} {spec.description}")
        lines += [
            f"{'':<10} {param.name}={param.default:g} (de {param.low:g} à {param.high:g})"
            for param in spec.params
        ]
    return payload, "\n".join(lines)


def _backtest(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    payload = lab.backtest(_request(args))
    return payload, _report(payload)


def _analyze(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    data = lab.analyze(args.symbol, args.interval, args.end)
    lines = [
        f"{data['symbol']} {data['interval']}, au {_day(data['as_of'])}, prix {data['close']:g}",
        f"Tendance : {TRENDS[data['trend']]} "
        f"({_percent(data['distance_to_200d_average'])} par rapport à la moyenne de 200 jours)",
        f"Volatilité sur 30 jours : {_share(data['volatility_30d'])}, "
        f"{LEVELS[data['volatility_level']]} pour ce marché",
        f"Baisse depuis le sommet : {_percent(data['drawdown_from_peak'])}, "
        f"il y a {data['days_since_peak']:.0f} jours",
        "",
        "Rendement des 30 jours suivants, dans le passé (P50, P10 à P90) :",
    ]
    for key, label in (("same_trend", "même tendance"), ("any_time", "toutes périodes")):
        past = data["what_followed"][key]
        lines.append(
            f"  {label:<16} {_percent(past['p50'])}, {_percent(past['p10'])} à "
            f"{_percent(past['p90'])} ({past['independent_months']} mois indépendants)"
            if past
            else f"  {label:<16} {MISSING}"
        )
    if today := data["today"]:
        low, high = (_share(-value) for value in reversed(today["drawdown_from_peak_between"]))
        lines += [
            "",
            f"Dernière bougie connue, au {_day(today['as_of'])}, sans détail à cause du coffre :",
            f"  tendance {TRENDS[today['trend']]}, volatilité {LEVELS[today['volatility_level']]}, "
            f"baisse depuis le sommet entre {low} et {high}",
        ]
        if today["stale"]:
            lines.append(f"  Données vieilles de {today['age_days']:.0f} jours : trader data sync")
    lines += ["", "Description du passé, pas une prévision."]
    return data, "\n".join(lines)


def _robustness(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    data = lab.robustness(args.run_id)
    if data["luck_check"] is None:
        return data, f"Critique {MISSING} : moins de 180 jours."
    ahead = sum(row["strategy_return"] > row["benchmark_return"] for row in data["periods"])
    lines = [
        f"Run {data['run_id']}, avance annuelle P50 {_percent(data['advantage_p50'])}",
        _luck(data["luck_check"]),
        f"Périodes en avance : {ahead} sur {len(data['periods'])}",
    ]
    if around := data["neighbours"]:
        lines.append(
            f"Réglages voisins ({around['count']}) : avance P50 médiane "
            f"{_percent(around['advantage_p50_median'])}, de "
            f"{_percent(around['advantage_p50_min'])} à {_percent(around['advantage_p50_max'])}"
        )
    lines += [
        f"Coûts x{row['multiplier']} : avance P50 {_percent(row['advantage_p50'])}"
        for row in data["costs"]
    ]
    lines += ["", "Pires baisses du marché (marché, stratégie) :"]
    lines += [
        f"  {_day(row['start'])} au {_day(row['end'])} : {_percent(row['benchmark_return'])}, "
        f"{_percent(row['strategy_return'])}"
        for row in data["worst_market_drops"]
    ]
    lines += ["", "Risque simulé sur un an, selon la part du capital engagée :"]
    lines += [
        f"  {_share(row['exposure']):>7} : P10 {_percent(row['return']['p10'])}, "
        f"probabilité de perte {_share(row['probability_of_loss'])}, de baisse de 50 % "
        f"{_share(row['probability_of_50pct_drop'])}"
        for row in data["one_year_risk"]["strategy"]
    ]
    lines += ["", *(f"Alerte : {item['text']}" for item in data["warnings"])]
    return data, "\n".join(lines).rstrip()


def _luck(luck: dict) -> str:
    state = "passe" if luck["passes"] else "ne passe pas"
    return (
        f"Hasard : p = {luck['p_value']:.3f}, corrigé pour {luck['trials']} essais "
        f"{luck['adjusted_p_value']:.3f} ; {state} la limite de {luck['limit']:.2f}"
    )


def _blind_create(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    name = lab.create_blind(args.interval)
    return {"name": name}, (
        f"Marché {name} créé en {args.interval}. Donnez ce nom à l'agent, puis, une fois son "
        f"hypothèse conclue : trader blind reveal {name}"
    )


def _blind_reveal(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    data = lab.reveal_blind(args.name)
    return data, (
        f"{data['name']} : {data['symbol']} {data['interval']}, "
        f"du {_day(data['start'])} au {_day(data['end'])}"
    )


def _runs(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    runs = lab.journal.runs()
    lines = [f"{lab.journal.trial_count()} configurations essayées, {len(runs)} runs"]
    lines += [
        f"{run['run_id']}  {run['symbol']} {run['interval']}  {_label(run)}  "
        f"{_percent(run['result']['total_return'])}"
        for run in runs
    ]
    return runs, "\n".join(lines)


def _run(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    payload = lab.journal.run(args.run_id)
    return payload, _report(payload)


def _hypotheses(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    hypotheses = lab.journal.hypotheses()
    lines = []
    for item in hypotheses:
        conclusion = item["conclusion"]
        lines += [
            f"n° {item['hypothesis_id']}, {_day(item['created_at'])} : {item['statement']}",
            f"    attendu : {item['expected']}, confiance {_share(item['confidence'])}, "
            f"{len(item['runs'])} runs",
            f"    {conclusion['outcome']} : {conclusion['explanation']}"
            if conclusion
            else "    en cours",
        ]
    return hypotheses, "\n".join(lines) or "Aucune hypothèse."


def _reports(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    reports = lab.journal.reports()
    lines = [
        f"n° {item['report_id']}, {_day(item['created_at'])}, {item['symbol']} : "
        f"{item['question']}\n    {DECISIONS[item['decision']]}"
        for item in reports
    ]
    return reports, "\n".join(lines) or "Aucun rapport."


def _report_show(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    payload = lab.journal.report(args.number)
    return payload, render_report(payload)


def _sprint_start(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    item = sprint.create(
        lab.journal, args.capital, args.goal / 100, args.minutes, args.model, args.budget
    )
    print(
        f"Défi n° {item['sprint_id']} lancé pour {item['minutes']} minutes. "
        "Suivez-le en direct : trader ui",
        file=sys.stderr,
        flush=True,
    )
    ended = sprint.run(lab.journal, lab.home, item["sprint_id"])
    return ended, _sprint_line(ended)


def _sprint_run(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    ended = sprint.run(lab.journal, lab.home, args.number)
    return ended, _sprint_line(ended)


def _sprint_serve(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    from .mcp_server import build_sprint

    build_sprint(sprint.Sprint(lab.journal, args.number)).run(transport="stdio")
    raise SystemExit(0)


def _sprint_list(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    items = lab.journal.sprints()
    return items, "\n".join(_sprint_line(item) for item in items) or "Aucun défi."


def _lessons_list(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    items = learning.notebook(lab.journal)
    return items, "\n".join(_lesson_line(item) for item in items) or "Aucune leçon."


def _lessons_refuse(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    lab.journal.refuse_lesson(args.number)
    return {"refused": args.number}, f"Leçon n° {args.number} refusée. Elle ne servira plus."


def _lesson_line(item: dict) -> str:
    status = {
        "testing": f"à vérifier ({item['given']} défis avec, {item['withheld']} sans, "
        f"{item['needed']} de chaque nécessaires)",
        "confirmed": "confirmée",
        "rejected": "rejetée : aucun effet utile démontré",
        "refused": "refusée par vous",
    }[item["status"]]
    return (
        f"Leçon n° {item['lesson_id']}, {status}\n    {item['text']}\n    Mesure : {item['label']}"
    )


def _sprint_line(item: dict) -> str:
    result = item["result"] or {}
    line = (
        f"Défi n° {item['sprint_id']}, {_day(item['created_at'])}, {item['model']} : "
        f"{item['capital']:.2f} $, objectif {_percent(item['goal'])} en {item['minutes']} minutes"
    )
    if item["ended_at"] is None:
        return f"{line}\n    en cours"
    if "final" not in result:
        return f"{line}\n    {result.get('error', MISSING)}"
    line += f"\n    résultat {result['final']:.2f} $ en {result['orders']} ordres, " + (
        "objectif atteint" if result["reached"] else "objectif manqué"
    )
    if "hold" in result:
        line += (
            f"\n    acheter et garder : {result['hold']:.2f} $ ; sur "
            f"{result['random_count']} joueurs au hasard, {result['random_beaten']} moins bien "
            f"et {result['random_ahead']} mieux"
        )
    return line


def _ui(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    from .webui import serve

    serve(lab, args.port, open_browser=not args.no_open)
    return None, "Interface fermée."


def _paper_start(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    account = lab.start_paper(args.symbol, args.capital, args.owner)
    return account, (
        f"Compte fictif n° {account['account_id']} ({account['owner']}) : {account['capital']:g} $ "
        f"sur {account['symbol']}, à partir du {_day(account['start'])} à minuit UTC.\n"
        "Aucun argent réel. L'agent décide avec l'outil paper_decide."
    )


def _paper_status(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    payload = lab.paper_status(args.owner)
    return payload, _paper(payload)


def _paper_stop(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    payload = lab.stop_paper(args.owner)
    return payload, _paper(payload)


def _paper(data: dict) -> str:
    state = f"arrêté le {_day(data['stopped_at'])}" if data["stopped_at"] else "actif"
    lines = [
        f"Compte fictif n° {data['account_id']}, {state} : {data['capital']:g} $ sur "
        f"{data['symbol']}, depuis le {_day(data['start'])}",
        f"Données au {_day(data['as_of'])}, {data['days']} jours écoulés",
    ]
    if data["today"]["stale"] and not data["stopped_at"]:
        lines.append(f"Données anciennes : trader data sync {data['symbol']}")
    if agent := data["agent"]:
        hold, others = data["buy_hold"], data["random"]
        lines += [
            "",
            f"{'':<20}{'agent':>12}{'acheter et garder':>20}",
            f"{'Capital':<20}{_amount(agent['final_equity']):>12}"
            f"{_amount(hold['final_equity']):>20}",
            f"{'Pire baisse':<20}{_percent(agent['max_drawdown']):>12}"
            f"{_percent(hold['max_drawdown']):>20}",
            f"{'Ordres (refusés)':<20}{agent['trades']:>8} ({agent['rejected_orders']})"
            f"{hold['trades']:>16} ({hold['rejected_orders']})",
            "",
            f"Part investie : {_share(agent['exposure'])}",
            f"Fait mieux que {others['beaten_by_agent']} témoins au hasard sur {others['count']}",
        ]
        if comparison := data["comparison"]:
            lines.append(f"Lecture : {VERDICTS[comparison['verdict']]}")
        else:
            lines.append("Trop court pour conclure : il faut 180 jours pour une fourchette.")
    lines += ["", f"Décisions : {len(data['decisions'])}"]
    for item in data["decisions"][-5:]:
        target = "ne rien changer" if item["exposure"] is None else _share(item["exposure"])
        result = {True: "hausse", False: "pas de hausse", None: "à venir"}[item["was_up"]]
        lines += [
            f"  {_day(item['execute_at'])} : {target} ; hausse à 7 jours estimée à "
            f"{_share(item['probability_up'])}, résultat : {result}",
            f"    {item['reason']}",
        ]
    lines += [
        "",
        _calibration("Prévisions à 7 jours", data["forecasts"]),
        _calibration("Hypothèses", data["hypotheses"]),
    ]
    return "\n".join(lines)


def _calibration(label: str, data: dict) -> str:
    if data["brier"] is None:
        return f"{label} : aucune à juger pour l'instant"
    lines = [
        f"{label} : {data['count']} jugées, score {data['brier']:.2f} "
        "(0 parfait, 0.25 comme à pile ou face)"
    ]
    if not data["enough"]:
        lines.append("  Trop peu pour juger la confiance de l'agent.")
    lines += [
        f"  annoncé {_share(row['announced'])}, observé {_share(row['observed'])} "
        f"({row['count']} cas)"
        for row in data["bins"]
    ]
    return "\n".join(lines)


def _vault_status(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    vault = lab.journal.vault()
    if vault is None:
        return None, "Coffre non fixé : il le sera au premier `trader data sync`."
    state = f"ouvert le {_day(vault['opened_at'])}" if vault["opened_at"] else "fermé"
    text = f"Coffre {state} ; il commence le {_day(vault['start'])}"
    return vault, f"{text}\n\n{_report(vault['result'])}" if vault["result"] else text


def _vault_open(lab: Lab, args: argparse.Namespace) -> tuple[object, str]:
    request = _request(args)
    if not sys.stdin.isatty():
        raise RefusedError("Seul l'utilisateur ouvre le coffre, dans un terminal interactif.")
    print("Le coffre ne s'ouvre qu'une fois, pour une seule stratégie.", file=sys.stderr)
    print("Tapez OUVRIR pour confirmer : ", end="", file=sys.stderr, flush=True)
    if sys.stdin.readline().strip() != "OUVRIR":
        raise RefusedError("Ouverture annulée, le coffre reste fermé.")
    payload = lab.open_vault(request)
    return payload, _report(payload)


def _report(run: dict) -> str:
    result, benchmark = run["result"], run["benchmark"]
    rows = (
        ("Capital final", "final_equity", _amount),
        ("Rendement total", "total_return", _percent),
        ("Rendement annuel", "annual_return", _percent),
        ("Pire baisse", "max_drawdown", _percent),
        ("Volatilité annuelle", "annual_volatility", _share),
        ("Ratio de Sharpe", "sharpe", _amount),
        ("Temps investi", "time_invested", _share),
        ("Ordres exécutés", "trades", str),
        ("Ordres refusés", "rejected_orders", str),
        ("Frais", "fees", _amount),
        ("Spread et slippage", "spread_and_slippage", _amount),
    )
    lines = [
        f"{run['symbol']} {run['interval']}, du {_day(run['start'])} au {_day(run['end'])}, "
        f"capital {run['capital']:g}",
        "",
        f"{'':<22}{_label(run):>28}{'acheter et garder':>20}",
    ]
    for label, key, render in rows:
        values = [
            MISSING if side[key] is None else render(side[key]) for side in (result, benchmark)
        ]
        lines.append(f"{label:<22}{values[0]:>28}{values[1]:>20}")
    lines.append("")
    if comparison := run["comparison"]:
        low, middle, high = (comparison["annual_advantage"][key] for key in ("p10", "p50", "p90"))
        lines += [
            f"Avance annuelle : P50 {_percent(middle)}, P10–P90 {_percent(low)} à {_percent(high)}",
            f"Lecture : {VERDICTS[comparison['verdict']]}",
        ]
    else:
        lines.append(f"Avance annuelle : {MISSING} (moins de 180 jours)")
    if run.get("luck_check"):
        lines.append(_luck(run["luck_check"]))
    if "trials" in run:
        lines.append(
            f"Configurations essayées : {run['trials']} "
            "(plus il y en a, plus un bon résultat peut venir du hasard)"
        )
    lines.append(
        f"Run {run['run_id']}, graine {run['seed']}, moteur {run['engine_version']}, "
        f"données {run['data_fingerprint']}"
    )
    return "\n".join(lines)


def _label(run: dict) -> str:
    params = ", ".join(f"{name}={value:g}" for name, value in run["params"].items())
    return f"{run['strategy']}({params})" if params else run["strategy"]


def _day(ms: int) -> str:
    return datetime.fromtimestamp(ms / 1000, UTC).strftime("%Y-%m-%d")


def _percent(value: float) -> str:
    return f"{value * 100:+.1f} %"


def _share(value: float) -> str:
    return f"{value * 100:.1f} %"


def _amount(value: float) -> str:
    return f"{value:.2f}"


if __name__ == "__main__":
    sys.exit(main())
