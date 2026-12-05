#!/usr/bin/env bash
# Ejecutar en AWS CloudShell, dentro de la carpeta "despliegue". Se puede repetir para actualizar.
set -euo pipefail

NOMBRE=escaner-biblioteca
ROL=$NOMBRE-rol
UMBRAL=${UMBRAL:-0.95}
REGION=${AWS_REGION:?Abre este script desde CloudShell}
CUENTA=$(aws sts get-caller-identity --query Account --output text)
BUCKET=$NOMBRE-$CUENTA-$REGION

echo "== 1/5 Preparando el paquete (librerías para Lambda)"
rm -rf build paquete.zip && mkdir build
pip install -q --target build --platform manylinux2014_x86_64 --platform manylinux_2_27_x86_64 --platform manylinux_2_28_x86_64 \
    --implementation cp --python-version 3.12 --only-binary=:all: numpy==2.2.6 onnxruntime==1.22.1 pillow==11.3.0
cp app/* build/
find build -name '__pycache__' -type d -exec rm -rf {} +
(cd build && zip -qr9 ../paquete.zip .)
ls -lh paquete.zip

echo "== 2/5 Subiendo el paquete a S3"
aws s3api head-bucket --bucket "$BUCKET" 2>/dev/null || aws s3 mb "s3://$BUCKET" --region "$REGION"
aws s3 cp paquete.zip "s3://$BUCKET/paquete.zip" --only-show-errors

echo "== 3/5 Rol de permisos (solo registros)"
if ! aws iam get-role --role-name $ROL >/dev/null 2>&1; then
  aws iam create-role --role-name $ROL --assume-role-policy-document \
    '{"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":"lambda.amazonaws.com"},"Action":"sts:AssumeRole"}]}' >/dev/null
  aws iam attach-role-policy --role-name $ROL --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
  sleep 15
fi
ROL_ARN=$(aws iam get-role --role-name $ROL --query Role.Arn --output text)

echo "== 4/5 Función Lambda"
if aws lambda get-function --function-name $NOMBRE >/dev/null 2>&1; then
  aws lambda update-function-code --function-name $NOMBRE --s3-bucket "$BUCKET" --s3-key paquete.zip >/dev/null
  aws lambda wait function-updated --function-name $NOMBRE
  aws lambda update-function-configuration --function-name $NOMBRE --environment "Variables={UMBRAL=$UMBRAL}" >/dev/null
  aws lambda wait function-updated --function-name $NOMBRE
else
  aws lambda create-function --function-name $NOMBRE --runtime python3.12 --architectures x86_64 \
    --handler lambda_function.lambda_handler --role "$ROL_ARN" --memory-size 2048 --timeout 30 \
    --environment "Variables={UMBRAL=$UMBRAL}" --code S3Bucket="$BUCKET",S3Key=paquete.zip >/dev/null
  aws lambda wait function-active-v2 --function-name $NOMBRE
fi

echo "== 5/5 Dirección web pública (HTTPS)"
if ! aws lambda get-function-url-config --function-name $NOMBRE >/dev/null 2>&1; then
  aws lambda create-function-url-config --function-name $NOMBRE --auth-type NONE >/dev/null
fi
POLITICA=$(aws lambda get-policy --function-name $NOMBRE --query Policy --output text 2>/dev/null || true)
if [[ $POLITICA != *url-publica* ]]; then
  aws lambda add-permission --function-name $NOMBRE --statement-id url-publica \
    --action lambda:InvokeFunctionUrl --principal '*' --function-url-auth-type NONE >/dev/null
fi
if [[ $POLITICA != *url-invocar* ]]; then
  aws lambda add-permission --function-name $NOMBRE --statement-id url-invocar \
    --action lambda:InvokeFunction --principal '*' --invoked-via-function-url >/dev/null
fi

URL=$(aws lambda get-function-url-config --function-name $NOMBRE --query FunctionUrl --output text)
echo
echo "LISTO. Abre en tu teléfono:  $URL"
curl -s "${URL}salud"; echo
