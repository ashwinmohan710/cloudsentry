output "dashboard_url" {
  value = "http://${aws_lb.main.dns_name}"
}

output "repository_url" {
  value = aws_ecr_repository.app.repository_url
}
