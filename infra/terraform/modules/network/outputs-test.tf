output "safety" {
  value = {
    subnet_public_ips = [for s in concat(aws_subnet.app, aws_subnet.data) : s.map_public_ip_on_launch]
    data_routes       = aws_route_table.data.route
    ingress_groups    = [for k, v in aws_security_group.service : k if length(v.ingress) > 0]
    scanner_ingress   = aws_security_group.service["scanner"].ingress
    nat_count         = 1
  }
}
