# DNS records that show other email providers the login codes are really from us

data "aws_route53_zone" "labs" {
  name         = var.email_domain
  private_zone = false
}

# Bounces go to a subdomain of ours instead of amazonses.com, so SPF matches our domain
resource "aws_sesv2_email_identity_mail_from_attributes" "login" {
  email_identity         = data.aws_sesv2_email_identity.login.email_identity
  mail_from_domain       = "mail.${var.email_domain}"
  behavior_on_mx_failure = "USE_DEFAULT_VALUE"
}

resource "aws_route53_record" "mail_from_mx" {
  zone_id = data.aws_route53_zone.labs.zone_id
  name    = "mail.${var.email_domain}"
  type    = "MX"
  ttl     = 600
  records = ["10 feedback-smtp.eu-west-2.amazonses.com"]
}

resource "aws_route53_record" "mail_from_spf" {
  zone_id = data.aws_route53_zone.labs.zone_id
  name    = "mail.${var.email_domain}"
  type    = "TXT"
  ttl     = 600
  records = ["v=spf1 include:amazonses.com ~all"]
}

# p=none only asks providers to check. It never blocks an email
resource "aws_route53_record" "dmarc" {
  zone_id         = data.aws_route53_zone.labs.zone_id
  name            = "_dmarc.${var.email_domain}"
  type            = "TXT"
  ttl             = 600
  records         = ["v=DMARC1; p=none;"]
  allow_overwrite = true
}
