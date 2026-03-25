output "kind_cluster_name" {
  value = kind_cluster.nexusops.name
}

output "kubernetes_endpoint" {
  value = kind_cluster.nexusops.endpoint
}

output "kubeconfig_raw" {
  value       = kind_cluster.nexusops.kubeconfig
  sensitive   = true
  description = "Raw kubeconfig from kind provider (write to file or use kind export kubeconfig)"
}
