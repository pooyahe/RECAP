#!/bin/bash
# Generate self-signed SSL certificate for HTTPS access

cd "$(dirname "$0")"

# Create certs directory if it doesn't exist
mkdir -p certs

HOST_IP=$(hostname -I | awk '{print $1}')
HOST_NAME=$(hostname)

# Check if certificate already exists
if [ -f "certs/cert.pem" ] && [ -f "certs/key.pem" ]; then
    echo "SSL certificates already exist in certs/"
    exit 0
fi

echo "Generating self-signed SSL certificate..."

OPENSSL_CONFIG=$(mktemp)
cat > "$OPENSSL_CONFIG" <<EOF
[req]
default_bits = 4096
prompt = no
default_md = sha256
x509_extensions = v3_req
distinguished_name = dn

[dn]
C = DE
ST = Bavaria
L = Munich
O = MeetingMemo
CN = ${HOST_IP}

[v3_req]
subjectAltName = @alt_names

[alt_names]
DNS.1 = localhost
DNS.2 = ${HOST_NAME}
IP.1 = 127.0.0.1
IP.2 = ${HOST_IP}
EOF

# Generate self-signed certificate valid for 365 days
openssl req -x509 -newkey rsa:4096 -nodes \
    -out certs/cert.pem \
    -keyout certs/key.pem \
    -days 365 \
    -config "$OPENSSL_CONFIG"

rm -f "$OPENSSL_CONFIG"

if [ $? -eq 0 ]; then
    echo "✓ SSL certificates generated successfully!"
    echo "  - Certificate: certs/cert.pem"
    echo "  - Private key: certs/key.pem"
    echo ""
    echo "⚠️  This is a self-signed certificate. Your browser will show a security warning."
    echo "   Click 'Advanced' and 'Proceed to localhost (unsafe)' to continue."
else
    echo "✗ Failed to generate SSL certificates."
    exit 1
fi
