#!/usr/bin/env bash
set -euo pipefail
[[ ${GITHUB_ACTIONS:-} == true && ${RUNNER_ENVIRONMENT:-} == github-hosted ]] ||
  { echo "Only run on a disposable GitHub-hosted runner."; exit 1; }

umask 077
mkdir "$RUNNER_TEMP/branchlog"
cd "$RUNNER_TEMP/branchlog"
curl -fsSL --retry 3 -o virtax-install \
  https://github.com/boxd-sh/virtax/releases/download/v0.1.27/virtax-install-linux-x86_64
echo "8effa1890d49fe3a1490805761eccfdb0b20040fc9b2c67538a7976b8d211bdd  virtax-install" | sha256sum -c -
chmod +x virtax-install

route=$(ip -4 route get 1.1.1.1)
ip=$(awk '{for(i=1;i<NF;i++) if ($i=="src") {print $(i+1); exit}}' <<< "$route")
iface=$(awk '{for(i=1;i<NF;i++) if ($i=="dev") {print $(i+1); exit}}' <<< "$route")
test -n "$ip" && test -n "$iface" || exit 1
printf '%s\n' "$ip" > address
sed -e "s/RUNNER_USER/$(id -un)/g" -e "s/RUNNER_ADDRESS/$ip/g" \
  -e "s/RUNNER_INTERFACE/$iface/g" "$GITHUB_WORKSPACE/.github/cluster.template.toml" > cluster.toml
./virtax-install up cluster.toml --dry-run

# The installer uses SSH even on one host. Restrict this temporary key to loopback.
sudo apt-get update -qq
sudo apt-get install -y openssh-server "linux-headers-$(uname -r)"
sudo systemctl start ssh
mkdir -p "$HOME/.ssh"
ssh-keygen -q -t ed25519 -N '' -f "$PWD/runner_key"
printf 'from="127.0.0.1" %s\n' "$(cat runner_key.pub)" >> "$HOME/.ssh/authorized_keys"
printf '127.0.0.1 %s\n' "$(cat /etc/ssh/ssh_host_ed25519_key.pub)" >> "$HOME/.ssh/known_hosts"
printf '\nHost 127.0.0.1\n  IdentityFile %s/runner_key\n  BatchMode yes\n' "$PWD" >> "$HOME/.ssh/config"
ssh 127.0.0.1 sudo -n true
timeout 18m ./virtax-install up cluster.toml
