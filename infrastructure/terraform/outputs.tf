output "application_url" {
  description = "Container Apps HTTPS endpoint"
  value       = "https://${azurerm_container_app.app.ingress[0].fqdn}"
}

output "resource_group_name" {
  value = azurerm_resource_group.app.name
}

output "image" {
  value = var.image
}
