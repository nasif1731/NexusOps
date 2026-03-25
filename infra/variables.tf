variable "cluster_name" {
  type        = string
  description = "local kind cluster name"
  default     = "nexusops"
}

variable "node_image" {
  type    = string
  default = "kindest/node:v1.30.0"
}

variable "deployment_name" {
  type    = string
  default = "nexusops-nginx"
}
