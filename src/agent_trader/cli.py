"""Commande `trader`. Texte en français dans un terminal, JSON sinon."""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime

from .engine import Costs
from .errors import LabError, RefusedError, UsageError
from .lab import Lab, Request
from .model import INTERVAL_MS
from .strategies import STRATEGIES

VERDICTS = {
    "above": "au-dessus d'« acheter et garder » dans au moins 90 % des tirages",
    "below": "en dessous d'« acheter et garder » dans au moins 90 % des tirages",
    "inconclusive": "écart non concluant avec « acheter et garder »",
}
MISSING = "non disponible"


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv == ["mcp"]:
        from .mcp_server import serve

        serve(Lab())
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

    runs = commands.add_parser("runs", help="journal des essais")
    runs_commands = runs.add_subparsers(required=True, metavar="action")
    runs_commands.add_parser("list", help="tous les runs").set_defaults(run=_runs)
    command = runs_commands.add_parser("show", help="un run en détail")
    command.add_argument("run_id")
    command.set_defaults(run=_run)

    command = commands.add_parser("hypotheses", help="hypothèses des agents et conclusions")
    command.set_defaults(run=_hypotheses)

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
