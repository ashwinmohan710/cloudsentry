variable "name" {
  type    = string
  default = "cloudsentry"
}

variable "region" {
  type    = string
  default = "us-east-1"
}

variable "image_tag" {
  type    = string
  default = "latest"
}

variable "allowed_cidr" {
  description = "Network allowed to reach the dashboard, for example your own IP as x.x.x.x/32."
  type        = string

  validation {
    condition     = can(cidrhost(var.allowed_cidr, 0))
    error_message = "allowed_cidr must be a valid CIDR block."
  }
}

variable "chaos_enabled" {
  description = "Allow failure injection from the dashboard."
  type        = bool
  default     = false
}
