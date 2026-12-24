variable "location" {
  type    = string
  default = "eastus"
}

variable "environment" {
  type    = string
  default = "development"
  validation {
    condition     = contains(["development", "staging", "production"], var.environment)
    error_message = "Select development, staging or production."
  }
}

variable "image" {
  type        = string
  description = "Verified GHCR image including the immutable digest (no tag)."
  validation {
    condition     = can(regex("^ghcr[.]io/[a-z0-9._-]+/[a-z0-9._-]+@sha256:[a-f0-9]{64}$", var.image))
    error_message = "Supply ghcr.io/owner/repository@sha256:<64 lowercase hex characters>."
  }
}

variable "port" {
  type    = number
  default = 8000
  validation {
    condition     = var.port >= 1 && var.port <= 65535 && floor(var.port) == var.port
    error_message = "Use an integer TCP port between 1 and 65535."
  }
}

variable "health_path" {
  type    = string
  default = "/health"
  validation {
    condition     = can(regex("^/[A-Za-z0-9_./-]*$", var.health_path))
    error_message = "Use an absolute HTTP path without a query string."
  }
}

variable "ghcr_username" {
  type        = string
  description = "Set only for a private GHCR package."
  default     = ""
}

variable "ghcr_token" {
  type        = string
  description = "Optional read:packages token. Protect state and plans when using a private package."
  default     = ""
  sensitive   = true
}
