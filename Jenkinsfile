pipeline {
    agent any

    environment {
        VENV = 'venv'
    }

    stages {
        stage('Checkout') {
            steps { checkout scm }
        }

        stage('Setup Python') {
            steps {
                sh '''
                rm -rf .uv ${VENV}
                python3 -m venv .uv
                .uv/bin/pip install uv
                .uv/bin/uv venv --seed --python 3.11 ${VENV}
                . ${VENV}/bin/activate
                pip install --upgrade pip
                pip install -r requirements.txt
                '''
            }
        }
        stage('Static analysis') {
            steps {
                sh '''
                . ${VENV}/bin/activate
                pip install pylint bandit
                pylint app --exit-zero
                bandit -r app -f json -o bandit-report.json || true
                '''
            }
            post {
                always { archiveArtifacts artifacts: 'bandit-report.json', allowEmptyArchive: true }
            }
        }

        stage('Unit tests') {
            steps {
                sh '''
                . ${VENV}/bin/activate
                pip install pytest pytest-cov
                pytest --cov=app --cov-report=xml
                '''
            }
            post {
                always { archiveArtifacts artifacts: 'coverage.xml', allowEmptyArchive: true }
            }
        }

        stage('SonarQube analysis') {
            steps {
                script {
                    def scannerHome = tool 'SonarScanner'
                    withSonarQubeEnv('MySonar') {
                        sh "${scannerHome}/bin/sonar-scanner"
                    }
                }
            }
        }

        stage('Quality Gate') {
            steps {
                timeout(time: 5, unit: 'MINUTES') {
                    waitForQualityGate abortPipeline: true
                }
            }
        }

        stage('Package') {
            steps {
                sh 'tar -czf microblog-package.tar.gz app microblog.py config.py requirements.txt migrations'
                archiveArtifacts artifacts: 'microblog-package.tar.gz'
            }
        }
    }
        post {
        success {
            withCredentials([string(credentialsId: 'slack-webhook-url', variable: 'SLACK_URL')]) {
                sh '''
                curl -s -X POST -H 'Content-type: application/json' --data '{"text":"SUCCESS: '"$JOB_NAME"' #'"$BUILD_NUMBER"' - '"$BUILD_URL"'"}' "$SLACK_URL"
                '''
            }
        }
        failure {
            withCredentials([string(credentialsId: 'slack-webhook-url', variable: 'SLACK_URL')]) {
                sh '''
                curl -s -X POST -H 'Content-type: application/json' --data '{"text":"FAILED: '"$JOB_NAME"' #'"$BUILD_NUMBER"' - '"$BUILD_URL"'"}' "$SLACK_URL"
                '''
            }
        }
    }
}
