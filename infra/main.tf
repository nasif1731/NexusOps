provider "kind" {}

resource "kind_cluster" "nexusops" {
  name           = var.cluster_name
  wait_for_ready = true
  node_image     = var.node_image
}

provider "kubernetes" {
  host                   = kind_cluster.nexusops.endpoint
  client_certificate     = kind_cluster.nexusops.client_certificate
  client_key             = kind_cluster.nexusops.client_key
  cluster_ca_certificate = kind_cluster.nexusops.cluster_ca_certificate
}

resource "kubernetes_config_map" "nginx" {
  metadata {
    name      = "nexusops-nginx-config"
    namespace = "default"
  }
  data = {
    "default.conf" = <<-EOT
      server {
        listen 80;
        listen [::]:80;
        location / {
          default_type text/plain;
          return 200 'NexusOps sacrificial nginx - ok\n';
        }
      }
    EOT
  }
}

resource "kubernetes_deployment" "nginx" {
  metadata {
    name      = var.deployment_name
    namespace = "default"
    labels = {
      app = var.deployment_name
    }
  }
  spec {
    replicas = 1
    selector {
      match_labels = {
        app = var.deployment_name
      }
    }
    template {
      metadata {
        labels = {
          app = var.deployment_name
        }
      }
      spec {
        container {
          name  = "nginx"
          image = "nginx:1.27-alpine"
          port {
            container_port = 80
          }
          volume_mount {
            name       = "cfg"
            mount_path = "/etc/nginx/conf.d"
            read_only  = true
          }
        }
        volume {
          name = "cfg"
          config_map {
            name = kubernetes_config_map.nginx.metadata[0].name
          }
        }
      }
    }
  }
}

resource "kubernetes_service" "nginx" {
  metadata {
    name      = var.deployment_name
    namespace = "default"
  }
  spec {
    selector = {
      app = var.deployment_name
    }
    port {
      port        = 80
      target_port = 80
    }
    type = "ClusterIP"
  }
}
