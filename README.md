### Ai Cost Manager

Pilotage des couts GPU par projet : marge, budget et facturation a l'usage pour une equipe IA

Les noms de champs, le CSV, les statuts et l'API sont figés dans [docs/contrat-commun.md](docs/contrat-commun.md).

### Installation

You can install this app using the [bench](https://github.com/frappe/bench) CLI:

```bash
cd $PATH_TO_YOUR_BENCH
bench get-app $URL_OF_THIS_REPO --branch version-16
bench install-app ai_cost_manager
```

### Contributing

This app uses `pre-commit` for code formatting and linting. Please [install pre-commit](https://pre-commit.com/#installation) and enable it for this repository:

```bash
cd apps/ai_cost_manager
pre-commit install
```

Pre-commit is configured to use the following tools for checking and formatting your code:

- ruff
- eslint
- prettier
- pyupgrade

### License

mit
