locals {
  services = {
    api     = { command = ["uvicorn", "cloudsentry.api.main:app", "--host", "0.0.0.0", "--port", "8000"], port = 8000 }
    worker  = { command = ["python", "-m", "cloudsentry.worker.main"], port = null }
    monitor = { command = ["uvicorn", "cloudsentry.monitor.main:app", "--host", "0.0.0.0", "--port", "8080"], port = 8080 }
  }
}

resource "aws_ecr_repository" "app" {
  name         = var.name
  force_delete = true

  image_scanning_configuration {
    scan_on_push = true
  }
}

resource "aws_ecs_cluster" "main" {
  name = var.name
}

resource "aws_service_discovery_private_dns_namespace" "main" {
  name = "${var.name}.internal"
  vpc  = aws_vpc.main.id
}

resource "aws_service_discovery_service" "api" {
  name = "api"

  dns_config {
    namespace_id = aws_service_discovery_private_dns_namespace.main.id
    dns_records {
      type = "A"
      ttl  = 10
    }
  }
}

resource "aws_ecs_task_definition" "service" {
  for_each                 = local.services
  family                   = "${var.name}-${each.key}"
  requires_compatibilities = ["FARGATE"]
  network_mode             = "awsvpc"
  cpu                      = 256
  memory                   = 512
  execution_role_arn       = aws_iam_role.execution.arn
  task_role_arn            = each.key == "monitor" ? aws_iam_role.monitor.arn : null

  container_definitions = jsonencode([{
    name         = each.key
    image        = "${aws_ecr_repository.app.repository_url}:${var.image_tag}"
    command      = each.value.command
    essential    = true
    portMappings = each.value.port == null ? [] : [{ containerPort = each.value.port }]
    environment = [
      { name = "REDIS_URL", value = "redis://${aws_elasticache_cluster.main.cache_nodes[0].address}:6379/0" },
      { name = "API_URL", value = "http://api.${var.name}.internal:8000" },
      { name = "CHAOS_ENABLED", value = tostring(var.chaos_enabled) },
      { name = "ALERT_TOPIC_ARN", value = aws_sns_topic.alerts.arn },
    ]
    secrets = [{ name = "DATABASE_URL", valueFrom = aws_secretsmanager_secret.database_url.arn }]
    logConfiguration = {
      logDriver = "awslogs"
      options = {
        "awslogs-group"         = aws_cloudwatch_log_group.service[each.key].name
        "awslogs-region"        = var.region
        "awslogs-stream-prefix" = each.key
      }
    }
  }])
}

resource "aws_ecs_service" "service" {
  for_each        = local.services
  name            = each.key
  cluster         = aws_ecs_cluster.main.id
  task_definition = aws_ecs_task_definition.service[each.key].arn
  desired_count   = 1
  launch_type     = "FARGATE"

  network_configuration {
    subnets          = aws_subnet.public[*].id
    security_groups  = [aws_security_group.app.id]
    assign_public_ip = true
  }

  dynamic "service_registries" {
    for_each = each.key == "api" ? [1] : []
    content {
      registry_arn = aws_service_discovery_service.api.arn
    }
  }

  dynamic "load_balancer" {
    for_each = each.key == "monitor" ? [1] : []
    content {
      target_group_arn = aws_lb_target_group.monitor.arn
      container_name   = "monitor"
      container_port   = 8080
    }
  }

  depends_on = [aws_lb_listener.http, aws_secretsmanager_secret_version.database_url]
}
