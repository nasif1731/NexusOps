# Point kubectl at the kind cluster created by Terraform (default name: nexusops).
param(
  [string]$ClusterName = "nexusops"
)

kind export kubeconfig --name $ClusterName
Write-Host "Exported kubeconfig for kind cluster '$ClusterName'. Try: kubectl config current-context"
