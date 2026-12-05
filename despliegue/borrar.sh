#!/usr/bin/env bash
# Elimina todo lo que creó desplegar.sh. Usar solo cuando ya no necesites la app.
set -uo pipefail
NOMBRE=escaner-biblioteca
CUENTA=$(aws sts get-caller-identity --query Account --output text)
BUCKET=$NOMBRE-$CUENTA-$AWS_REGION
aws lambda delete-function-url-config --function-name $NOMBRE
aws lambda delete-function --function-name $NOMBRE
aws s3 rm "s3://$BUCKET/paquete.zip" && aws s3 rb "s3://$BUCKET"
aws iam detach-role-policy --role-name $NOMBRE-rol --policy-arn arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole
aws iam delete-role --role-name $NOMBRE-rol
aws logs delete-log-group --log-group-name /aws/lambda/$NOMBRE
