#!/bin/bash
# OpenHelm K3s Cluster Installation Script
# Run this on the master node (network-pi)

set -e

echo "=== OpenHelm K3s Installation ==="
echo ""

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo -e "${RED}Please run as root${NC}"
    exit 1
fi

# Detect node type
HOSTNAME=$(hostname)
echo -e "${GREEN}Installing on: ${HOSTNAME}${NC}"

# Common setup for all nodes
setup_common() {
    echo "Configuring system..."

    # Enable cgroups (required for k3s)
    if ! grep -q "cgroup" /boot/firmware/cmdline.txt 2>/dev/null; then
        sed -i 's/$/ cgroup_memory=1 cgroup_enable=memory/' /boot/firmware/cmdline.txt
        echo -e "${YELLOW}Cgroups enabled - reboot required after install${NC}"
    fi

    # Disable swap
    swapoff -a
    sed -i '/ swap / s/^/#/' /etc/fstab

    # Set kernel parameters
    cat > /etc/sysctl.d/99-kubernetes.conf << EOF
net.bridge.bridge-nf-call-iptables = 1
net.bridge.bridge-nf-call-ip6tables = 1
net.ipv4.ip_forward = 1
EOF
    sysctl --system

    # Install dependencies
    apt-get update
    apt-get install -y curl open-iscsi nfs-common
}

# Install K3s master (network-pi)
install_master() {
    echo -e "${GREEN}Installing K3s master...${NC}"

    curl -sfL https://get.k3s.io | sh -s - server \
        --disable traefik \
        --disable servicelb \
        --write-kubeconfig-mode 644 \
        --node-label "openhelm.io/role=network"

    # Wait for k3s to be ready
    echo "Waiting for K3s to start..."
    sleep 30

    # Get token for workers
    TOKEN=$(cat /var/lib/rancher/k3s/server/node-token)
    MASTER_IP=$(hostname -I | awk '{print $1}')

    echo ""
    echo -e "${GREEN}=== K3s Master Installed ===${NC}"
    echo ""
    echo "Run this on worker nodes:"
    echo ""
    echo -e "${YELLOW}curl -sfL https://get.k3s.io | K3S_URL=https://${MASTER_IP}:6443 K3S_TOKEN=${TOKEN} sh -${NC}"
    echo ""

    # Save worker join command
    cat > /root/k3s-worker-join.sh << EOF
#!/bin/bash
curl -sfL https://get.k3s.io | K3S_URL=https://${MASTER_IP}:6443 K3S_TOKEN=${TOKEN} sh -
EOF
    chmod +x /root/k3s-worker-join.sh

    echo "Join command saved to: /root/k3s-worker-join.sh"
}

# Install K3s worker
install_worker() {
    echo -e "${GREEN}Installing K3s worker...${NC}"

    if [ -z "$K3S_URL" ] || [ -z "$K3S_TOKEN" ]; then
        echo -e "${RED}K3S_URL and K3S_TOKEN must be set${NC}"
        echo "Export them from the master node, or run:"
        echo "  K3S_URL=https://<master-ip>:6443 K3S_TOKEN=<token> ./install.sh"
        exit 1
    fi

    curl -sfL https://get.k3s.io | sh -

    echo -e "${GREEN}Worker installed. Node will appear in cluster shortly.${NC}"
}

# Label nodes based on hostname
label_node() {
    echo "Labeling node ${HOSTNAME}..."

    case $HOSTNAME in
        nav-pi|nav*)
            kubectl label node $HOSTNAME openhelm.io/role=navigation --overwrite
            ;;
        ai-pi|ai*)
            kubectl label node $HOSTNAME openhelm.io/role=ai --overwrite
            kubectl label node $HOSTNAME openhelm.io/gpu=hailo-8l --overwrite
            kubectl taint node $HOSTNAME gpu=hailo:NoSchedule --overwrite
            ;;
        storage-pi|storage*)
            kubectl label node $HOSTNAME openhelm.io/role=storage --overwrite
            ;;
        network-pi|network*)
            kubectl label node $HOSTNAME openhelm.io/role=network --overwrite
            ;;
        *)
            echo -e "${YELLOW}Unknown hostname, skipping labeling${NC}"
            ;;
    esac
}

# Deploy OpenHelm applications
deploy_openhelm() {
    echo -e "${GREEN}Deploying OpenHelm...${NC}"

    SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

    # Apply base configuration
    kubectl apply -f "${SCRIPT_DIR}/base/"

    # Wait for namespaces
    sleep 5

    # Apply applications
    kubectl apply -f "${SCRIPT_DIR}/apps/"

    echo ""
    echo -e "${GREEN}=== OpenHelm Deployed ===${NC}"
    echo ""
    kubectl get pods -n openhelm
}

# Main
setup_common

case $HOSTNAME in
    network-pi|network*|master*)
        install_master
        sleep 10
        label_node
        deploy_openhelm
        ;;
    *)
        if [ -n "$K3S_URL" ] && [ -n "$K3S_TOKEN" ]; then
            install_worker
        else
            echo ""
            echo "This doesn't appear to be the master node."
            echo "To install as worker, run on master first, then:"
            echo "  K3S_URL=https://<master-ip>:6443 K3S_TOKEN=<token> ./install.sh"
            echo ""
            read -p "Install as master anyway? (y/N) " -n 1 -r
            echo
            if [[ $REPLY =~ ^[Yy]$ ]]; then
                install_master
            fi
        fi
        ;;
esac

echo ""
echo -e "${GREEN}Installation complete!${NC}"
echo ""
echo "Next steps:"
echo "  1. Reboot if cgroups were enabled"
echo "  2. Install workers using the join command"
echo "  3. Label worker nodes after they join"
echo "  4. Access dashboard at http://$(hostname -I | awk '{print $1}')"
