'use strict';
// nginx in front of N site processes: one server block per site Host, proxy settings as the
// multitenant reference's nginx.conf (deploy/multitenant/nginx.conf), so both shapes take one proxy hop.
//   node nginx-conf.js <dir> <listenPort>
const fs = require('node:fs'), path = require('node:path');
const [dir, port] = process.argv.slice(2);
const sites = JSON.parse(fs.readFileSync(path.join(dir, 'sites.private.json'), 'utf8'));
const common = `    client_max_body_size 2m;
    proxy_http_version 1.1;
    proxy_set_header Host $http_host;
    proxy_connect_timeout 5s;
    proxy_send_timeout 30s;
    proxy_read_timeout 60s;
    location ^~ /socket.io/ {
      proxy_set_header Host $http_host;
      proxy_set_header Upgrade $http_upgrade;
      proxy_set_header Connection $connection_upgrade;
      proxy_buffering off;
      proxy_read_timeout 3600s;
      proxy_pass http://$upstream_site;
    }
    location / { proxy_pass http://$upstream_site; }`;
const out = [`worker_processes auto;
pid /tmp/nginx.pid;
error_log /dev/null;
events { worker_connections 4096; }
http {
  access_log off;
  server_tokens off;
  server_names_hash_bucket_size 128;
  server_names_hash_max_size 4096;
  map $http_upgrade $connection_upgrade { default upgrade; '' close; }`];
for (const s of sites) out.push(`  server {\n    listen ${port};\n    server_name ${s.host};\n    set $upstream_site 127.0.0.1:${s.port};\n${common}\n  }`);
out.push(`  server { listen ${port} default_server; return 404; }`, '}');
process.stdout.write(out.join('\n') + '\n');
