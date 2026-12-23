resource "aws_db_subnet_group" "this" {
  name       = "${var.name}-db-subnets"
  subnet_ids = var.private_subnet_ids

  tags = { Name = "${var.name}-db-subnets" }
}

resource "aws_security_group" "db" {
  name        = "${var.name}-db-sg"
  description = "Postgres access, rules added by the ECS module"
  vpc_id      = var.vpc_id

  tags = { Name = "${var.name}-db-sg" }
}

# Gets a new ID each time the stack is rebuilt, so every final snapshot has a unique name
resource "terraform_data" "snapshot_suffix" {}

resource "aws_db_instance" "this" {
  identifier     = "${var.name}-db"
  engine         = "postgres"
  engine_version = "17"
  instance_class = var.instance_class

  allocated_storage = 20
  storage_type      = "gp3"
  storage_encrypted = true

  db_name                     = var.db_name
  username                    = var.db_username
  manage_master_user_password = true

  db_subnet_group_name   = aws_db_subnet_group.this.name
  vpc_security_group_ids = [aws_security_group.db.id]
  publicly_accessible    = false
  multi_az               = false

  backup_retention_period    = 1
  auto_minor_version_upgrade = true
  apply_immediately          = true
  deletion_protection        = false

  # Restore from this snapshot when the database is created (null = start empty)
  snapshot_identifier = var.snapshot_identifier

  # Save the data when the database is destroyed
  skip_final_snapshot       = false
  final_snapshot_identifier = "${var.name}-db-final-${substr(terraform_data.snapshot_suffix.id, 0, 8)}"

  lifecycle {
    # Only used at creation. Without this, a changed value would replace a running database
    ignore_changes = [snapshot_identifier]
  }
}

