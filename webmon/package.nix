{ lib, python314Packages, openssh, callPackage }:

python314Packages.buildPythonApplication {
  pname = "hmux-webmon";
  version = "0.1.0";
  pyproject = true;
  src = ./.;

  build-system = with python314Packages; [
    hatchling
  ];
  dependencies = [
    python314Packages.websockets
    python314Packages.cryptography
    (callPackage ../agentmon-tui/package.nix { python3Packages = python314Packages; })
  ];
  nativeCheckInputs = [
    openssh
    python314Packages.pytestCheckHook
  ];
  pythonImportsCheck = [ "webmon" ];
  makeWrapperArgs = [
    "--prefix"
    "PATH"
    ":"
    (lib.makeBinPath [ openssh ])
  ];

  meta.mainProgram = "webmon";
}
