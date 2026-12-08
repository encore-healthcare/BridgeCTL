# Modified by Encore Healthcare, 2026
# Smoke tests for the code changed in this fork. No network, no Docker daemon.
import os
import pathlib
from types import SimpleNamespace
from unittest import mock

import pytest

from src import bridge_container_builder, bridge_container_runner, models
from src.bridge_container_builder import BridgeContainerBuilder
from src.bridge_container_runner import BridgeContainerRunner
from src.bridge_rpm_download import BridgeRpmDownload
from src.bridge_rpm_tableau_com import BridgeRpmTableauCom
from src import docker_client
from src.docker_client import ContainerLabels, DockerClient
from src.driver_caddy.driver_script_generator import DriverDefLoader, DriverScriptGenerator
from src.models import BridgeContainerSettings, BridgeRequest, BridgeRpmSource, LoggerInterface, PatToken

ROOT_LOGS = "/root/Documents/My_Tableau_Bridge_Repository/Logs"
TABLEAU_LOGS = "/home/tableau/Documents/My_Tableau_Bridge_Repository/Logs"


class ListLogger(LoggerInterface):
    def __init__(self):
        self.lines = []

    def info(self, msg: str = ""):
        self.lines.append(("info", msg))

    def warning(self, msg: str):
        self.lines.append(("warning", msg))

    def error(self, msg: str, ex: Exception = None):
        self.lines.append(("error", msg))


def make_req(version="20261.26.0605.2203", user_as_tableau=False, mem_limit=None):
    return BridgeRequest(bridge=BridgeContainerSettings(
        include_drivers=["mysql"], base_image="registry.access.redhat.com/ubi9/ubi:latest", linux_distro="rhel9",
        bridge_rpm_version_tableau_com=version, user_as_tableau=user_as_tableau, mem_limit=mem_limit))


# --- RPM version ---

@pytest.mark.parametrize("version", [None, "", "2026.1", "20261.26.0605", "20261.26.0605.2203; rm -rf /"])
def test_check_rpm_version_rejects_bad_format(version):
    with mock.patch("src.bridge_rpm_tableau_com.requests.head") as head:
        assert "must look like" in BridgeRpmTableauCom.check_rpm_version(version)
        head.assert_not_called()


def test_check_rpm_version_head_request():
    with mock.patch("src.bridge_rpm_tableau_com.requests.head") as head:
        head.return_value = SimpleNamespace(ok=False, status_code=404)
        error = BridgeRpmTableauCom.check_rpm_version("20262.26.0603.1643")
        assert "HTTP 404" in error and "TableauBridge-20262.26.0603.1643.x86_64.rpm" in error
        head.return_value = SimpleNamespace(ok=True, status_code=200)
        assert BridgeRpmTableauCom.check_rpm_version("20261.26.0605.2203") is None


def test_build_fails_on_missing_rpm_without_rewriting_settings(tmp_path):
    req = make_req(version="20262.26.0603.1643")
    logger = ListLogger()
    with mock.patch("src.bridge_rpm_tableau_com.requests.head", return_value=SimpleNamespace(ok=False, status_code=404)), \
            mock.patch("src.bridge_rpm_download.bridge_settings_file_util.save_settings") as save:
        rpm = BridgeRpmDownload(logger, BridgeRpmSource.tableau_com, str(tmp_path)).route_download_request_for_bridge_rpm(req)
    assert rpm is None
    assert req.bridge.bridge_rpm_version_tableau_com == "20262.26.0603.1643"
    save.assert_not_called()
    assert any(level == "error" and "HTTP 404" in msg for level, msg in logger.lines)


def test_cached_rpm_skips_availability_check(tmp_path):
    (tmp_path / "TableauBridge-20261.26.0605.2203.x86_64.rpm").write_bytes(b"")
    with mock.patch("src.bridge_rpm_tableau_com.requests.head") as head, \
            mock.patch("src.bridge_rpm_tableau_com.download_util.download_file") as download:
        rpm = BridgeRpmDownload(ListLogger(), BridgeRpmSource.tableau_com, str(tmp_path)).route_download_request_for_bridge_rpm(make_req())
    assert rpm == "TableauBridge-20261.26.0605.2203.x86_64.rpm"
    head.assert_not_called()
    download.assert_not_called()


# --- entrypoint ---

@pytest.mark.parametrize("version,user_as_tableau,expected", [
    ("20261.26.0605.2203", False, True),
    ("20251.25.0415.1018", False, True),
    ("20243.25.0114.1153", False, True),
    ("20242.24.1011.1414", False, False),
    ("20261.26.0605.2203", True, False),
    (None, False, False),
])
def test_use_minerva(version, user_as_tableau, expected):
    assert make_req(version, user_as_tableau).bridge.use_minerva() is expected


def build_with_mocks(tmp_path, monkeypatch, req):
    """Run the real BridgeContainerBuilder.build_bridge_image with Docker, the RPM download and drivers mocked."""
    buildimg = tmp_path / "buildimg"
    monkeypatch.setattr(bridge_container_builder, "buildimg_path", str(buildimg))
    monkeypatch.setattr(bridge_container_builder, "buildimg_drivers_path", buildimg / "drivers")
    monkeypatch.setattr(bridge_container_builder, "bridge_client_config_path", buildimg / "TabBridgeClientConfiguration.txt")
    monkeypatch.setattr(models, "LOG_DIR", tmp_path / "log")
    logger = ListLogger()
    builder = BridgeContainerBuilder(logger, req)
    builder.docker_client = mock.Mock()
    builder.docker_client.run_build_bridge_image.return_value = [{"stream": "Successfully built"}]
    builder.rpm_download = mock.Mock()
    builder.rpm_download.route_download_request_for_bridge_rpm.return_value = \
        f"TableauBridge-{req.bridge.bridge_rpm_version_tableau_com}.x86_64.rpm"
    builder.driver_script_generator = mock.Mock()
    builder.driver_script_generator.gen.return_value = []
    assert builder.build_bridge_image() is True
    labels = builder.docker_client.run_build_bridge_image.call_args.args[3]
    return (buildimg / "start-bridgeclient.sh").read_text(), (buildimg / "Dockerfile").read_text(), labels, logger


@pytest.mark.parametrize("version", ["20261.26.0605.2203", "20243.25.0114.1153"])
def test_build_root_execs_run_bridge(tmp_path, monkeypatch, version):
    script, dockerfile, labels, _ = build_with_mocks(tmp_path, monkeypatch, make_req(version=version))
    assert "\nexec /opt/tableau/tableau_bridge/bin/run-bridge.sh -e \\\n" in script
    assert "TabBridgeClientWorker" not in script
    assert "\nUSER root\n" in dockerfile
    assert labels[ContainerLabels.tableau_bridge_logs_path] == ROOT_LOGS
    assert ContainerLabels.tableau_bridge_logs_dir_ready not in labels


def test_build_tableau_user_starts_worker(tmp_path, monkeypatch):
    script, dockerfile, labels, logger = build_with_mocks(tmp_path, monkeypatch, make_req(user_as_tableau=True))
    assert "\nexec /opt/tableau/tableau_bridge/bin/TabBridgeClientWorker -e \\\n" in script
    assert "bin/run-bridge.sh" not in script
    assert "\nUSER tableau\n" in dockerfile
    assert f"mkdir -p {TABLEAU_LOGS} && chown -R tableau:tableau /home/tableau/Documents" in dockerfile
    assert labels[ContainerLabels.tableau_bridge_logs_path] == TABLEAU_LOGS
    assert labels[ContainerLabels.tableau_bridge_logs_dir_ready] == "true"
    assert any(level == "warning" and "TabBridgeClientWorker is started directly" in msg for level, msg in logger.lines)


# --- container runtime ---

def run_with_mocks(tmp_path, monkeypatch, image_labels, mem_limit=None):
    token = PatToken(name="pat-example", secret="s", sitename="examplesite", pod_url="https://example.invalid",
                     user_email="a@example.invalid", pool_id="pool-1", pool_name="Pool")
    logger = ListLogger()
    runner = BridgeContainerRunner(logger, make_req(mem_limit=mem_limit), token)
    runner.docker_client = mock.Mock()
    runner.docker_client.get_image_details.return_value = SimpleNamespace(short_id="abc", labels=image_labels)
    runner.docker_client.get_container_by_name.return_value = None
    monkeypatch.setattr(bridge_container_runner, "LOG_DIR", tmp_path)
    monkeypatch.setattr(bridge_container_runner.TableauCloudLogin, "is_token_valid",
                        staticmethod(lambda t: SimpleNamespace(is_success=True)))
    app = SimpleNamespace(img_registry_type="Local Docker", selected_image_tag="img")
    assert runner.run_bridge_container_in_docker(app) is True
    return runner.docker_client.run_bridge_container.call_args.args, tmp_path / "bridge" / "bridge_examplesite_pat-example", logger


@pytest.fixture
def umask_022():
    old = os.umask(0o022)
    yield
    os.umask(old)


READY = {ContainerLabels.tableau_bridge_logs_dir_ready: "true"}


@pytest.mark.parametrize("image_labels,logs_path,mode", [
    ({ContainerLabels.tableau_bridge_logs_path: ROOT_LOGS}, ROOT_LOGS, 0o755),
    ({ContainerLabels.tableau_bridge_logs_path: TABLEAU_LOGS, **READY}, TABLEAU_LOGS, 0o777),
])
def test_runner_mounts_logs_path_from_image_label(tmp_path, monkeypatch, umask_022, image_labels, logs_path, mode):
    args, host_dir, _ = run_with_mocks(tmp_path, monkeypatch, image_labels, "12g")
    assert args[4] == {str(host_dir): {"bind": logs_path, "mode": "rw"}}
    assert args[7] == "12g"
    assert host_dir.stat().st_mode & 0o777 == mode


def test_runner_skips_logs_mount_without_label(tmp_path, monkeypatch):
    args, host_dir, logger = run_with_mocks(tmp_path, monkeypatch, {})
    assert args[4] == {}
    assert args[7] is None
    assert not host_dir.exists()
    assert any(level == "warning" and ContainerLabels.tableau_bridge_logs_path in msg for level, msg in logger.lines)


def test_runner_skips_logs_mount_for_older_tableau_image(tmp_path, monkeypatch):
    # tableau-user images built before the fork lack the pre-created Logs folder
    args, host_dir, logger = run_with_mocks(tmp_path, monkeypatch, {ContainerLabels.tableau_bridge_logs_path: TABLEAU_LOGS})
    assert args[4] == {}
    assert not host_dir.exists()
    assert any(level == "warning" and "predates" in msg for level, msg in logger.lines)


def test_runner_chmod_failure_still_mounts(tmp_path, monkeypatch):
    def deny(self, mode):
        raise PermissionError(mode)
    monkeypatch.setattr(pathlib.Path, "chmod", deny)
    args, host_dir, logger = run_with_mocks(tmp_path, monkeypatch, {ContainerLabels.tableau_bridge_logs_path: TABLEAU_LOGS, **READY})
    assert args[4] == {str(host_dir): {"bind": TABLEAU_LOGS, "mode": "rw"}}
    assert any(level == "warning" and "sudo chmod 777" in msg for level, msg in logger.lines)


@pytest.mark.parametrize("mem_limit", [None, "12g"])
def test_run_bridge_container_docker_args(monkeypatch, mem_limit):
    client = mock.Mock()
    monkeypatch.setattr(docker_client.docker, "from_env", lambda: client)
    DockerClient.run_bridge_container(mock.Mock(), "img", "name", {}, {}, {}, None, "bridge", mem_limit)
    kwargs = client.containers.run.call_args.kwargs
    assert kwargs["restart_policy"] == {"Name": "unless-stopped"}
    assert kwargs["init"] is True
    assert kwargs["mem_limit"] == mem_limit
    assert kwargs["memswap_limit"] == mem_limit


# --- drivers ---

def test_drivers_yaml_valid_and_mysql_el9():
    loader = DriverDefLoader(ListLogger())
    assert loader.validate_def_file() is None
    gen = DriverScriptGenerator(ListLogger(), "/nonexistent")
    gen.pre_post_scripts, gen.drivers_def = loader.load_driver_defs()
    rhel9 = gen.get_driver_definition("mysql", "rhel9")
    assert "el9" in rhel9.download_url and "mysql-connector-odbc-8.0.33-1.el9" in rhel9.install
    assert "[MySQL ODBC 8.0 Unicode Driver]" in rhel9.test
    rhel8 = gen.get_driver_definition("mysql", "rhel8")
    assert "el8" in rhel8.download_url and "mysql-connector-odbc-8.0.33-1.el8" in rhel8.install
    assert loader.get_driver_names("rhel9").count("mysql") == 1
