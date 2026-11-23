"""任务级意图评测配置的读取与校验。

配置只描述“跑什么、怎么判”，不保存 Gold、评分规则或凭据明文。
所有相对路径都按配置文件所在目录解析。
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml
from evals.task.process.intent_evals.datasets.import_datasets_to_langfuse import (
    DEFAULT_ENV_FILE,
    load_env_file,
)
from evals.task.process.intent_evals.scripts.evaluator import EVALUATOR_REGISTRY
from evals.task.process.intent_evals.scripts.metrics import (
    CLASSIFICATION_FAMILIES,
    METRIC_TYPES,
    MetricSpec,
)

_ENV_REF = re.compile(r"^\$\{([A-Za-z_][A-Za-z0-9_]*)\}$")
_PARAMETER_KEYS = frozenset({"assistant_id", "model_name", "thinking_enabled"})


@dataclass(frozen=True)
class Settings:
    """运行级参数。"""

    concurrency: int
    timeout_seconds: float
    output: Path
    env_file: Path


@dataclass(frozen=True)
class HarnessAuth:
    """评估对象的授权参数；密码不进入 repr。"""

    type: str
    user: str | None = None
    password: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class Harness:
    """一个可被评测的 Agent 入口。"""

    name: str
    run_type: str
    url: str
    auth: HarnessAuth
    assistant_id: str
    model_name: str | None
    thinking_enabled: bool


@dataclass(frozen=True)
class DatasetOption:
    """数据集注册项。"""

    name: str
    local: Path
    langfuse_name: str
    langfuse_version: str | None


@dataclass(frozen=True)
class DatasetRegistry:
    """一个本地数据集版本及其可选项。"""

    version: str
    path: Path
    langfuse_version: str | None
    options: dict[str, DatasetOption]


@dataclass(frozen=True)
class EvaluatorConfig:
    """逐样本评估器注册项。"""

    name: str
    type: str
    enabled: bool
    judge: str | None = None
    prompt: Path | None = None


@dataclass(frozen=True)
class JudgeModel:
    """Judge 模型连接参数。"""

    name: str
    model: str
    base_url: str
    api_key: str = field(repr=False)
    thinking_enabled: bool = False


@dataclass(frozen=True)
class JudgeConfig:
    """Judge 全局开关、提示词与模型列表。"""

    enable: bool
    prompt_path: Path
    prompt: str = field(repr=False)
    models: tuple[JudgeModel, ...]


@dataclass(frozen=True)
class Experiment:
    """实验方案。"""

    name: str
    enabled: bool
    dataset_version: str
    dataset_options: tuple[str, ...]
    harnesses: tuple[str, ...]
    judge: str | None
    evaluators: tuple[str, ...] | None
    metrics: tuple[str, ...] | None
    parameters: dict[str, Any]


@dataclass(frozen=True)
class EvalConfig:
    """一份完整的任务级评估配置。"""

    path: Path
    settings: Settings
    harnesses: dict[str, Harness]
    datasets: DatasetRegistry
    evaluators: dict[str, EvaluatorConfig]
    metrics: dict[str, MetricSpec]
    judge: JudgeConfig
    experiments: tuple[Experiment, ...]


def _resolve_path(base: Path, value: Any, *, field_name: str) -> Path:
    """解析配置中的相对路径。

    Args:
        base: 配置文件所在目录。
        value: 配置值。
        field_name: 出错时显示的字段名。

    Returns:
        绝对路径。

    Raises:
        ValueError: 值不是非空字符串。
    """
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} 必须是非空路径")
    path = Path(value).expanduser()
    return path if path.is_absolute() else (base / path).resolve()


def _resolve_env_ref(value: Any, *, field_name: str) -> str:
    """解析 ``${ENV_VAR}`` 形式的凭据引用。

    Args:
        value: 配置值。
        field_name: 出错时显示的字段名。

    Returns:
        解析后的字符串；不是 ``${VAR}`` 形式时原样返回。

    Raises:
        ValueError: 值非法或引用的环境变量未设置。
    """
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} 必须是非空字符串")
    match = _ENV_REF.fullmatch(value.strip())
    if match is None:
        return value
    name = match.group(1)
    resolved = os.environ.get(name)
    if not resolved:
        raise ValueError(f"{field_name} 引用的环境变量 {name} 未设置")
    return resolved


def _parse_parameters(entries: Any, *, owner: str) -> dict[str, Any]:
    """把单键对象列表转成参数字典。

    Args:
        entries: 配置中的 ``parameter`` 列表；允许存在空占位项。
        owner: 出错时显示的配置位置。

    Returns:
        参数字典。

    Raises:
        ValueError: 结构错误或参数名未知。
    """
    if entries is None:
        return {}
    if not isinstance(entries, list):
        raise ValueError(f"{owner}.parameter 必须是列表")
    parameters: dict[str, Any] = {}
    for entry in entries:
        if entry is None:
            continue
        if not isinstance(entry, dict) or len(entry) != 1:
            raise ValueError(f"{owner}.parameter 的每一项必须是单键对象")
        key, value = next(iter(entry.items()))
        if key not in _PARAMETER_KEYS:
            raise ValueError(
                f"{owner}.parameter 不支持 {key!r}；可选 {sorted(_PARAMETER_KEYS)}"
            )
        parameters[key] = value
    return parameters


def _load_settings(raw: Any, base: Path) -> Settings:
    """读取 ``settings`` 段。"""
    if not isinstance(raw, dict):
        raise ValueError("配置缺少 settings 对象")
    concurrency = raw.get("concurrency", 1)
    if (
        isinstance(concurrency, bool)
        or not isinstance(concurrency, int)
        or concurrency < 1
    ):
        raise ValueError("settings.concurrency 必须是正整数")
    timeout_seconds = raw.get("timeout_seconds", 300)
    if (
        isinstance(timeout_seconds, bool)
        or not isinstance(timeout_seconds, int | float)
        or timeout_seconds <= 0
    ):
        raise ValueError("settings.timeout_seconds 必须是正数")
    output = _resolve_path(base, raw.get("output"), field_name="settings.output")
    env_file = _resolve_path(
        base,
        raw.get("env_file", str(DEFAULT_ENV_FILE)),
        field_name="settings.env_file",
    )
    return Settings(
        concurrency=concurrency,
        timeout_seconds=float(timeout_seconds),
        output=output,
        env_file=env_file,
    )


def _load_harnesses(raw: Any, base: Path) -> dict[str, Harness]:
    """读取 ``harness`` 注册表。"""
    if not isinstance(raw, list) or not raw:
        raise ValueError("配置缺少 harness 列表")
    harnesses: dict[str, Harness] = {}
    for entry in raw:
        if not isinstance(entry, dict):
            raise ValueError("harness 的每一项必须是对象")
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("harness.name 必须是非空字符串")
        if name in harnesses:
            raise ValueError(f"harness 名称重复：{name}")
        run_type = entry.get("run_type")
        if run_type != "gateway":
            raise ValueError(f"harness {name} 的 run_type 当前只支持 gateway")
        url = entry.get("url")
        if not isinstance(url, str) or not url.strip():
            raise ValueError(f"harness {name} 缺少 url")
        auth_raw = entry.get("auth")
        if not isinstance(auth_raw, dict):
            raise ValueError(f"harness {name} 缺少 auth 对象")
        auth_type = auth_raw.get("type")
        if auth_type not in {"account", "auth-token"}:
            raise ValueError(
                f"harness {name} 的 auth.type 必须是 account 或 auth-token"
            )
        user = password = None
        if auth_type == "account":
            user = _resolve_env_ref(
                auth_raw.get("user"), field_name=f"harness {name} user"
            )
            password = _resolve_env_ref(
                auth_raw.get("password"), field_name=f"harness {name} password"
            )
        parameters = _parse_parameters(entry.get("parameter"), owner=f"harness {name}")
        assistant_id = parameters.get("assistant_id")
        if not isinstance(assistant_id, str) or not assistant_id.strip():
            raise ValueError(
                f"harness {name} 的 parameter.assistant_id 必须是非空字符串"
            )
        model_name = parameters.get("model_name") or None
        if model_name is not None and not isinstance(model_name, str):
            raise ValueError(f"harness {name} 的 parameter.model_name 必须是字符串")
        thinking_enabled = parameters.get("thinking_enabled", False)
        if not isinstance(thinking_enabled, bool):
            raise ValueError(
                f"harness {name} 的 parameter.thinking_enabled 必须是布尔值"
            )
        harnesses[name] = Harness(
            name=name,
            run_type=run_type,
            url=url.rstrip("/"),
            auth=HarnessAuth(type=auth_type, user=user, password=password),
            assistant_id=assistant_id.strip(),
            model_name=model_name.strip() if isinstance(model_name, str) else None,
            thinking_enabled=thinking_enabled,
        )
    return harnesses


def _load_datasets(raw: Any, base: Path) -> DatasetRegistry:
    """读取 ``datasets`` 注册表。"""
    if not isinstance(raw, dict):
        raise ValueError("配置缺少 datasets 对象")
    version = raw.get("version")
    if not isinstance(version, str) or not version.strip():
        raise ValueError("datasets.version 必须是非空字符串")
    path = raw.get("path")
    datasets_path = (
        _resolve_path(base, path, field_name="datasets.path")
        if path is not None
        else (base.parent / "datasets" / version).resolve()
    )
    if not datasets_path.is_dir():
        raise ValueError(f"数据集目录不存在：{datasets_path}")
    global_version = raw.get("langfuse_version")
    if global_version is not None and not isinstance(global_version, str):
        raise ValueError("datasets.langfuse_version 必须是字符串")
    options_raw = raw.get("options")
    if not isinstance(options_raw, list) or not options_raw:
        raise ValueError("datasets.options 必须是非空列表")
    options: dict[str, DatasetOption] = {}
    for entry in options_raw:
        if not isinstance(entry, dict):
            raise ValueError("datasets.options 的每一项必须是对象")
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("datasets.options.name 必须是非空字符串")
        if name in options:
            raise ValueError(f"数据集名称重复：{name}")
        local_value = entry.get("local")
        if not isinstance(local_value, str) or not local_value.strip():
            raise ValueError(f"数据集 {name} 缺少 local")
        local = _resolve_path(
            datasets_path, local_value, field_name=f"数据集 {name} local"
        )
        if not local.is_file():
            raise ValueError(f"数据集文件不存在：{local}")
        langfuse_name = entry.get("langfuse_name")
        if langfuse_name is None:
            relative = local.relative_to(datasets_path)
            stem = local.stem
            if len(relative.parts) == 1:
                langfuse_name = f"intent_evals/{stem}"
            else:
                langfuse_name = f"intent_evals/{relative.parts[0]}/{stem}"
        if not isinstance(langfuse_name, str) or not langfuse_name.startswith(
            "intent_evals/"
        ):
            raise ValueError(
                f"数据集 {name} 的 langfuse_name 必须以 intent_evals/ 开头"
            )
        option_version = entry.get("langfuse_version", global_version)
        if option_version is not None and not isinstance(option_version, str):
            raise ValueError(f"数据集 {name} 的 langfuse_version 必须是字符串")
        options[name] = DatasetOption(
            name=name,
            local=local,
            langfuse_name=langfuse_name,
            langfuse_version=option_version,
        )
    return DatasetRegistry(
        version=version,
        path=datasets_path,
        langfuse_version=global_version,
        options=options,
    )


def _load_evaluators(raw: Any, base: Path) -> dict[str, EvaluatorConfig]:
    """读取 ``evaluators`` 注册表。"""
    if not isinstance(raw, list) or not raw:
        raise ValueError("配置缺少 evaluators 列表")
    evaluators: dict[str, EvaluatorConfig] = {}
    for entry in raw:
        if not isinstance(entry, dict):
            raise ValueError("evaluators 的每一项必须是对象")
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("evaluators.name 必须是非空字符串")
        if name in evaluators:
            raise ValueError(f"评估器名称重复：{name}")
        evaluator_type = entry.get("type")
        if evaluator_type not in EVALUATOR_REGISTRY:
            raise ValueError(
                f"评估器 {name} 的 type 未知：{evaluator_type!r}；可选 {sorted(EVALUATOR_REGISTRY)}"
            )
        enabled = entry.get("enabled", True)
        if not isinstance(enabled, bool):
            raise ValueError(f"评估器 {name} 的 enabled 必须是布尔值")
        judge = entry.get("judge")
        prompt_value = entry.get("prompt")
        if evaluator_type != "judge_slot" and (
            judge is not None or prompt_value is not None
        ):
            raise ValueError(f"评估器 {name} 不是 judge_slot，不支持 judge/prompt")
        if judge is not None and (not isinstance(judge, str) or not judge.strip()):
            raise ValueError(f"评估器 {name} 的 judge 必须是非空字符串")
        prompt = (
            _resolve_path(base, prompt_value, field_name=f"评估器 {name} prompt")
            if prompt_value is not None
            else None
        )
        evaluators[name] = EvaluatorConfig(
            name=name,
            type=evaluator_type,
            enabled=enabled,
            judge=judge,
            prompt=prompt,
        )
    return evaluators


def _load_metrics(raw: Any) -> dict[str, MetricSpec]:
    """读取 ``metrics`` 注册表。"""
    if not isinstance(raw, list) or not raw:
        raise ValueError("配置缺少 metrics 列表")
    metrics: dict[str, MetricSpec] = {}
    for entry in raw:
        if not isinstance(entry, dict):
            raise ValueError("metrics 的每一项必须是对象")
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("metrics.name 必须是非空字符串")
        if name in metrics:
            raise ValueError(f"指标名称重复：{name}")
        metric_type = entry.get("type")
        if metric_type not in METRIC_TYPES:
            raise ValueError(
                f"指标 {name} 的 type 未知：{metric_type!r}；可选 {sorted(METRIC_TYPES)}"
            )
        if metric_type == "mean":
            if not isinstance(entry.get("score"), str) and not isinstance(
                entry.get("source"), str
            ):
                raise ValueError(f"指标 {name} 缺少 score 或 source")
        elif metric_type == "sum":
            if not isinstance(entry.get("score"), str):
                raise ValueError(f"指标 {name} 缺少 score")
        elif metric_type == "micro_f1":
            for key in ("tp", "fp", "fn"):
                if not isinstance(entry.get(key), str):
                    raise ValueError(f"指标 {name} 缺少 {key}")
        elif metric_type == "classification":
            family = entry.get("family")
            if family not in CLASSIFICATION_FAMILIES:
                raise ValueError(
                    f"指标 {name} 的 family 未知：{family!r}；可选 {sorted(CLASSIFICATION_FAMILIES)}"
                )
        else:
            if not isinstance(entry.get("source"), str):
                raise ValueError(f"指标 {name} 缺少 source")
        metrics[name] = MetricSpec(
            name=name,
            type=metric_type,
            family=entry.get("family"),
            score=entry.get("score"),
            applicable=entry.get("applicable"),
            tp=entry.get("tp"),
            fp=entry.get("fp"),
            fn=entry.get("fn"),
            source=entry.get("source"),
            dimension=entry.get("dimension"),
            description=entry.get("description"),
            unit=entry.get("unit"),
            higher_is_better=entry.get("higher_is_better"),
            threshold=entry.get("threshold"),
        )
    return metrics


def _load_judge(raw: Any, base: Path) -> JudgeConfig:
    """读取 ``judge_configs`` 段。"""
    if not isinstance(raw, dict):
        raise ValueError("配置缺少 judge_configs 对象")
    enable = raw.get("enable", False)
    if not isinstance(enable, bool):
        raise ValueError("judge_configs.enable 必须是布尔值")
    prompt_path = _resolve_path(
        base,
        raw.get("prompt", "prompts/judge_prompt.md"),
        field_name="judge_configs.prompt",
    )
    prompt = ""
    if enable:
        if not prompt_path.is_file():
            raise ValueError(f"Judge prompt 不存在：{prompt_path}")
        prompt = prompt_path.read_text(encoding="utf-8").strip()
        if not prompt:
            raise ValueError(f"Judge prompt 为空：{prompt_path}")
    models_raw = raw.get("models", [])
    if not isinstance(models_raw, list):
        raise ValueError("judge_configs.models 必须是列表")
    models: list[JudgeModel] = []
    for entry in models_raw:
        if not isinstance(entry, dict):
            raise ValueError("judge_configs.models 的每一项必须是对象")
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("judge model 的 name 必须是非空字符串")
        model = entry.get("model")
        base_url = entry.get("base_url")
        if not isinstance(model, str) or not model.strip():
            raise ValueError(f"judge model {name} 缺少 model")
        if not isinstance(base_url, str) or not base_url.strip():
            raise ValueError(f"judge model {name} 缺少 base_url")
        api_key = _resolve_env_ref(
            entry.get("api_key"), field_name=f"judge model {name} api_key"
        )
        thinking_enabled = entry.get("thinking_enabled", False)
        if not isinstance(thinking_enabled, bool):
            raise ValueError(f"judge model {name} 的 thinking_enabled 必须是布尔值")
        models.append(
            JudgeModel(
                name=name,
                model=model,
                base_url=base_url.rstrip("/"),
                api_key=api_key,
                thinking_enabled=thinking_enabled,
            )
        )
    if enable and not models:
        raise ValueError("judge_configs.enable=true 时至少需要一个 model")
    names = [model.name for model in models]
    if len(names) != len(set(names)):
        raise ValueError("judge model 名称重复")
    return JudgeConfig(
        enable=enable,
        prompt_path=prompt_path,
        prompt=prompt,
        models=tuple(models),
    )


def _load_experiments(
    raw: Any,
    *,
    datasets: DatasetRegistry,
    harnesses: dict[str, Harness],
    evaluators: dict[str, EvaluatorConfig],
    metrics: dict[str, MetricSpec],
    judge: JudgeConfig,
) -> tuple[Experiment, ...]:
    """读取 ``experiments`` 列表并校验引用。"""
    if not isinstance(raw, list) or not raw:
        raise ValueError("配置缺少 experiments 列表")
    experiments: list[Experiment] = []
    seen: set[str] = set()
    judge_names = {model.name for model in judge.models}
    for entry in raw:
        if not isinstance(entry, dict):
            raise ValueError("experiments 的每一项必须是对象")
        name = entry.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError("experiment.name 必须是非空字符串")
        if name in seen:
            raise ValueError(f"实验名称重复：{name}")
        seen.add(name)
        enabled = entry.get("enabled", True)
        if not isinstance(enabled, bool):
            raise ValueError(f"实验 {name} 的 enabled 必须是布尔值")
        dataset_raw = entry.get("dataset")
        if not isinstance(dataset_raw, dict):
            raise ValueError(f"实验 {name} 缺少 dataset 对象")
        dataset_version = dataset_raw.get("version", datasets.version)
        if dataset_version != datasets.version:
            raise ValueError(
                f"实验 {name} 的 dataset.version={dataset_version!r} 与 datasets.version={datasets.version!r} 不一致"
            )
        option_names = dataset_raw.get("options")
        if option_names is None:
            option_names = list(datasets.options)
        if not isinstance(option_names, list) or not option_names:
            raise ValueError(f"实验 {name} 的 dataset.options 必须是非空列表")
        for option_name in option_names:
            if option_name not in datasets.options:
                raise ValueError(f"实验 {name} 引用了未知数据集：{option_name}")
        harness_names = entry.get("harnesses")
        if harness_names is None:
            harness_names = list(harnesses)
        if isinstance(harness_names, str):
            harness_names = [harness_names]
        if not isinstance(harness_names, list) or not harness_names:
            raise ValueError(f"实验 {name} 的 harnesses 必须是非空列表")
        for harness_name in harness_names:
            if harness_name not in harnesses:
                raise ValueError(f"实验 {name} 引用了未知 harness：{harness_name}")
        judge_name = entry.get("judge")
        if judge_name is not None:
            if not isinstance(judge_name, str) or judge_name not in judge_names:
                raise ValueError(f"实验 {name} 引用了未知 judge：{judge_name!r}")
        evaluator_names = entry.get("evaluators")
        if evaluator_names is not None:
            if not isinstance(evaluator_names, list) or not evaluator_names:
                raise ValueError(f"实验 {name} 的 evaluators 必须是非空列表")
            for evaluator_name in evaluator_names:
                if evaluator_name not in evaluators:
                    raise ValueError(f"实验 {name} 引用了未知评估器：{evaluator_name}")
        metric_names = entry.get("metrics")
        if metric_names is not None:
            if not isinstance(metric_names, list) or not metric_names:
                raise ValueError(f"实验 {name} 的 metrics 必须是非空列表")
            for metric_name in metric_names:
                if metric_name not in metrics:
                    raise ValueError(f"实验 {name} 引用了未知指标：{metric_name}")
        experiments.append(
            Experiment(
                name=name,
                enabled=enabled,
                dataset_version=dataset_version,
                dataset_options=tuple(option_names),
                harnesses=tuple(harness_names),
                judge=judge_name,
                evaluators=tuple(evaluator_names)
                if evaluator_names is not None
                else None,
                metrics=tuple(metric_names) if metric_names is not None else None,
                parameters=_parse_parameters(
                    entry.get("parameter"), owner=f"实验 {name}"
                ),
            )
        )
    return tuple(experiments)


def load_eval_config(path: Path) -> EvalConfig:
    """读取并校验一份任务级评估配置。

    Args:
        path: YAML 配置文件路径。

    Returns:
        解析后的 ``EvalConfig``。

    Raises:
        ValueError: 文件不存在、YAML 非法或字段校验失败。
    """
    if not path.is_file():
        raise ValueError(f"配置文件不存在：{path}")
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"配置文件不是合法 YAML：{exc}") from exc
    if not isinstance(raw, dict):
        raise ValueError("配置文件根节点必须是对象")
    base = path.resolve().parent
    settings = _load_settings(raw.get("settings"), base)
    # 配置显式指定的凭据文件必须覆盖外部同名变量，否则外部 LANGFUSE_* 会把
    # 实验写到另一个项目；凭据文件是本次评测的唯一凭据来源。
    load_env_file(settings.env_file, override=True)
    harnesses = _load_harnesses(raw.get("harness"), base)
    datasets = _load_datasets(raw.get("datasets"), base)
    evaluators = _load_evaluators(raw.get("evaluators"), base)
    metrics = _load_metrics(raw.get("metrics"))
    judge = _load_judge(raw.get("judge_configs"), base)
    experiments = _load_experiments(
        raw.get("experiments"),
        datasets=datasets,
        harnesses=harnesses,
        evaluators=evaluators,
        metrics=metrics,
        judge=judge,
    )
    return EvalConfig(
        path=path.resolve(),
        settings=settings,
        harnesses=harnesses,
        datasets=datasets,
        evaluators=evaluators,
        metrics=metrics,
        judge=judge,
        experiments=experiments,
    )


def select_experiments(config: EvalConfig, name: str | None) -> tuple[Experiment, ...]:
    """按名称或启用状态选择实验。"""
    if name is not None:
        selected = [
            experiment for experiment in config.experiments if experiment.name == name
        ]
        if not selected:
            raise ValueError(f"未找到实验：{name}")
        return tuple(selected)
    selected = [experiment for experiment in config.experiments if experiment.enabled]
    if not selected:
        raise ValueError("没有启用的实验")
    return tuple(selected)


def select_harnesses(
    config: EvalConfig, experiment: Experiment, name: str | None
) -> tuple[Harness, ...]:
    """选择实验要运行的 harness。"""
    names = (name,) if name is not None else experiment.harnesses
    selected = []
    for harness_name in names:
        harness = config.harnesses.get(harness_name)
        if harness is None:
            raise ValueError(f"未知 harness：{harness_name}")
        selected.append(harness)
    return tuple(selected)


def select_datasets(
    config: EvalConfig, experiment: Experiment, name: str | None
) -> tuple[DatasetOption, ...]:
    """选择实验要运行的数据集；支持注册名或 Langfuse 名称。"""
    names = (name,) if name is not None else experiment.dataset_options
    selected = []
    for dataset_name in names:
        option = config.datasets.options.get(dataset_name)
        if option is None:
            option = next(
                (
                    item
                    for item in config.datasets.options.values()
                    if item.langfuse_name == dataset_name
                ),
                None,
            )
        if option is None:
            raise ValueError(f"未知数据集：{dataset_name}")
        selected.append(option)
    return tuple(selected)


def select_judge(
    config: EvalConfig, experiment: Experiment, *, enabled: bool = True
) -> JudgeModel | None:
    """选择实验使用的 Judge 模型。"""
    if not enabled:
        return None
    if not config.judge.enable:
        if experiment.judge is not None:
            raise ValueError(
                f"实验 {experiment.name} 指定了 judge，但 judge_configs.enable=false"
            )
        return None
    name = experiment.judge
    if name is None and config.judge.models:
        return config.judge.models[0]
    for model in config.judge.models:
        if model.name == name:
            return model
    raise ValueError(f"实验 {experiment.name} 未找到 judge：{name!r}")
