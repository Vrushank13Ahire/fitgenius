pipeline {
    agent any

    environment {
        AWS_REGION = 'ap-south-1'
        AWS_ACCOUNT_ID = '069916201151'
        ECR_REPOSITORY = 'fitgenius'
        APP_INSTANCE_ID = 'i-048fc24f8c4daa99a'

        IMAGE_URI = "${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/${ECR_REPOSITORY}"
    }

    stages {

        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Verify Tools') {
            steps {
                sh '''
                    aws --version
                    docker --version
                '''
            }
        }

        stage('Build Docker Image') {
            steps {
                sh '''
                    docker build -t ${IMAGE_URI}:${BUILD_NUMBER} .
                '''
            }
        }

        stage('Login to AWS ECR') {
            steps {
                sh '''
                    aws ecr get-login-password --region ${AWS_REGION} |
                    docker login --username AWS --password-stdin ${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com
                '''
            }
        }

        stage('Push Image to ECR') {
            steps {
                sh '''
                    docker tag ${IMAGE_URI}:${BUILD_NUMBER} ${IMAGE_URI}:latest

                    docker push ${IMAGE_URI}:${BUILD_NUMBER}
                    docker push ${IMAGE_URI}:latest
                '''
            }
        }

        stage('Deploy to App EC2') {
            steps {
                script {
                    def commandId = sh(
                        script: """
                            aws ssm send-command \
                                --instance-ids ${env.APP_INSTANCE_ID} \
                                --document-name AWS-RunShellScript \
                                --parameters 'commands=[
                                    "set -e",
                                    "aws ecr get-login-password --region ${env.AWS_REGION} | docker login --username AWS --password-stdin ${env.AWS_ACCOUNT_ID}.dkr.ecr.${env.AWS_REGION}.amazonaws.com",
                                    "docker pull ${env.IMAGE_URI}:${env.BUILD_NUMBER}",
                                    "docker run --rm --env-file /opt/fitgenius/.env ${env.IMAGE_URI}:${env.BUILD_NUMBER} python manage.py migrate --noinput",
                                    "docker stop fitgenius-app || true",
                                    "docker rm fitgenius-app || true",
                                    "docker run -d --name fitgenius-app --restart unless-stopped --env-file /opt/fitgenius/.env -p 80:8000 ${env.IMAGE_URI}:${env.BUILD_NUMBER}",
                                    "docker image prune -f"
                                ]' \
                                --region ${env.AWS_REGION} \
                                --query "Command.CommandId" \
                                --output text
                        """,
                        returnStdout: true
                    ).trim()

                    echo "SSM Deployment Command ID: ${commandId}"

                    sh """
                        aws ssm wait command-executed \
                            --command-id ${commandId} \
                            --instance-id ${env.APP_INSTANCE_ID} \
                            --region ${env.AWS_REGION} || true
                    """

                    def status = sh(
                        script: """
                            aws ssm get-command-invocation \
                                --command-id ${commandId} \
                                --instance-id ${env.APP_INSTANCE_ID} \
                                --region ${env.AWS_REGION} \
                                --query Status \
                                --output text
                        """,
                        returnStdout: true
                    ).trim()

                    sh """
                        aws ssm get-command-invocation \
                            --command-id ${commandId} \
                            --instance-id ${env.APP_INSTANCE_ID} \
                            --region ${env.AWS_REGION} \
                            --query StandardOutputContent \
                            --output text
                    """

                    if (status != 'Success') {
                        error("Deployment failed. SSM status: ${status}")
                    }

                    echo 'FitGenius deployment successful!'
                }
            }
        }
    }

    post {
        always {
            sh '''
                docker logout ${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com || true
            '''
        }
    }
}