# AeroFind AWS kurulumu

Bu klasörü ekip reposunun köküne ekleyin. Üç şablon, bütçe uyarılarını, ortak ağı ve fotoğraf işleme altyapısını sırasıyla kurar. Frontend geliştiricisi kendi EC2 sunucusunu kurar. Backend geliştiricisi backend EC2 sunucusunu ve RDS MySQL’i oluşturur.

## Hazırlık

AWS CLI v2, AWS SAM CLI ve çalışır durumda Docker gerekir. Ekip hesabında faturalama, CloudFormation, VPC, IAM, Lambda, S3 ve CloudWatch için yetkili bir AWS profili kullanın. Aynı isimle önceden elle oluşturulmuş kaynaklar varsa yeni stack açmadan önce hangi kaynakların kullanılacağını ekiple netleştirin. Aşağıdaki değişkenlerdeki örnek değerleri gerçek profil, e-posta, SSH IP adresleri ve benzersiz bucket adıyla değiştirin. Komutlar bu klasörün kökünde çalıştırılır.

```sh
export AWS_PROFILE='EKIP_PROFILI'
export AWS_REGION='eu-central-1'
export BUDGET_EMAIL='hesap-sahibi@example.com'
export FRONTEND_SSH_CIDR='192.0.2.10/32'
export BACKEND_SSH_CIDR='198.51.100.10/32'
export IMAGE_BUCKET='aerofind-images-ekip-benzersiz-ek'

aws sts get-caller-identity
```

Dönen hesap kimliğini ekibin hesabıyla karşılaştırın. Profil IAM Identity Center kullanıyorsa önce `aws sso login --profile "$AWS_PROFILE"` çalıştırın. Kimlik bilgilerini repo veya uygulama `.env` dosyasına koymayın.

## 1. Maliyet uyarıları

```sh
aws cloudformation deploy \
  --template-file infrastructure/budget.yaml \
  --stack-name aerofind-budget --region us-east-1 \
  --parameter-overrides "BudgetEmail=$BUDGET_EMAIL" \
  --no-fail-on-empty-changeset
```

Bütçe AWS hesabının tamamındaki maliyeti izler. Aylık tutar 10 USD, uyarılar %50, %80 ve %100. Hesap kredileri maliyet hesabından çıkarılır. Uyarı, kaynakları otomatik kapatmaz. Billing ekranını da takip edin. Ağ ve fotoğraf kaynakları Frankfurt’ta kurulur.

## 2. Ağ ve ekibe ilk teslim

```sh
aws cloudformation deploy \
  --template-file infrastructure/network.yaml --stack-name aerofind-network \
  --parameter-overrides "FrontendSshCidr=$FRONTEND_SSH_CIDR" "BackendSshCidr=$BACKEND_SSH_CIDR" \
  --tags Project=AeroFind --no-fail-on-empty-changeset

aws cloudformation describe-stacks --stack-name aerofind-network \
  --query 'Stacks[0].Outputs[].[OutputKey,OutputValue]' --output table
```

Çıktılar bölgeyi, VPC kimliğini, üç subnet kimliğini ve üç Security Group kimliğini verir. Frontend’e public subnet ve frontend SG’yi verin. Backend’e ağ çıktılarının tamamını verin. Backend ve frontend EC2 aynı public subnet’te, RDS iki private subnet’i içeren bir DB subnet group’ta çalışır. RDS için `Publicly accessible: No` seçin. EC2 ve RDS’yi ekip hazır olduğunda açın.

Varsayılan AZ’ler kullanılamıyorsa `PublicAvailabilityZone` ve `SecondPrivateAvailabilityZone` parametrelerine iki farklı Frankfurt AZ’si girin. Demo trafiği belirli bir ağla sınırlanacaksa `WebCidr` parametresini verin. `EnableHttps=true` parametresi, frontend’de TLS kurulduğunda 443 erişimini açar.

## 3. S3, IAM ve Lambda

```sh
sam validate --lint --template-file infrastructure/media.yaml --region "$AWS_REGION"
sam build --use-container --template-file infrastructure/media.yaml

sam deploy --template-file .aws-sam/build/template.yaml \
  --stack-name aerofind-media --region "$AWS_REGION" --resolve-s3 \
  --capabilities CAPABILITY_NAMED_IAM --tags Project=AeroFind \
  --parameter-overrides "ImageBucketName=$IMAGE_BUCKET" \
  --confirm-changeset --no-fail-on-empty-changeset

aws cloudformation describe-stacks --stack-name aerofind-media \
  --query 'Stacks[0].Outputs[].[OutputKey,OutputValue]' --output table
```

Backend geliştiricisine bucket adını ve `aerofind-ec2-role` instance profile’ını verin. Backend EC2’ye profili atadıktan sonra `AWS_REGION=eu-central-1` ve `S3_BUCKET=<gerçek bucket adı>` değerlerini uygulamaya girin. S3 prefix’leri ilk nesneler yazıldığında görünür. SAM’in paketleme bucket’ı, uygulamanın fotoğraf bucket’ından ayrıdır.

## 4. Gerçek AWS testi ve teslim

Kişisel veri içermeyen, en az bir kenarı 400 pikselden uzun bir JPEG’i `backpack.jpg` adıyla hazırlayın. Her test yeni bir anahtar kullanır, böylece önceki bir thumbnail yanlışlıkla başarı kanıtı olmaz.

```sh
TEST_KEY="demo-$(date -u +%Y%m%dT%H%M%SZ)-$$/backpack.jpg"
aws s3 cp ./backpack.jpg "s3://$IMAGE_BUCKET/uploads/$TEST_KEY"
```

Lambda çalıştıktan sonra şunları doğrulayın.

```sh
aws s3api head-object --bucket "$IMAGE_BUCKET" --key "thumbnails/$TEST_KEY"
aws s3 cp "s3://$IMAGE_BUCKET/thumbnails/$TEST_KEY" ./thumbnail-test.jpg
aws logs tail /aws/lambda/aerofind-image-processor --since 10m
```

Küçük kopyanın JPEG olduğunu, her kenarının en fazla 400 piksel olduğunu ve en-boy oranının korunduğunu kontrol edin. Lambda **Errors** metriğine bakın. Ardından arayüzle `/api/health` (200), giriş, yeni eşya oluşturma, fotoğraf yükleme (201) ve eşya detayındaki orijinal fotoğraf bağlantısını doğrulayın. Arayüzde küçük kopyanın gösterilmesi uygulama tarafında ek çalışma gerektirir. Ekran görüntüsü listesi ve rapor iskeleti [teslim belgesinde](delivery.md).

## 5. Proje sonunda temizleme

Üç ekip üyesinin onayını ve GitHub kodu, SQL yedeği, örnek fotoğraflar, ekran görüntüleri ile demo videosunu doğrulayın. Ardından yalnızca AeroFind kaynaklarını kaldırın.

1. Frontend ve backend EC2’leri, RDS’yi ve RDS subnet group’u kaldırın. Gereksiz EBS, public IP, snapshot ve yedeklerin kalmadığını kontrol edin.
2. Uygulama bucket’ının içeriğini yedek kontrolünden sonra boşaltın ve `aerofind-media` stack’ini silin. Bu stack S3 tetikleyicisini, bucket’ı, Lambda’yı, log grubunu ve IAM kaynaklarını yönetir.
3. `aerofind-network` stack’ini silin. Ayrı olarak `us-east-1` bölgesindeki `aerofind-budget` stack’ini kaldırın.
4. SAM paketleme bucket’ı ortak kullanımdaysa sadece bu projeye ait paketleri temizleyin. Billing’i gecikmeli ücretler için sonraki günlerde yeniden kontrol edin.

AWS başvuru belgeleri [SAM derleme](https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/serverless-sam-cli-using-build.html), [S3 ve Lambda tetikleyicileri](https://docs.aws.amazon.com/lambda/latest/dg/with-s3.html) ve [CloudFormation bütçesi](https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-budgets-budget.html).
