
pipeline {
    agent any

    options {
        timestamps()
        skipDefaultCheckout(true)
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }

    environment {
        PYTHON_PATH = 'C:\\Users\\hp\\AppData\\Local\\Programs\\Python\\Python314\\python.exe'
        VENV_PATH = '.venv-ci'
    }

    stages {

        stage('Git Checkout') {
            steps {
                checkout scm
                echo 'Source code checkout completed.'
            }
        }

        stage('Environment Setup') {
            steps {
                bat '''
                    "%PYTHON_PATH%" --version
                    "%PYTHON_PATH%" -m venv "%VENV_PATH%"
                    "%VENV_PATH%\\Scripts\\python.exe" -m pip install --upgrade pip
                    "%VENV_PATH%\\Scripts\\python.exe" -m pip install -r requirements.txt
                '''
            }
        }

        stage('Automated Testing') {
            steps {
                bat '''
                    if not exist reports mkdir reports
                    "%VENV_PATH%\\Scripts\\python.exe" -m pytest -v --junitxml=reports\\pytest-results.xml
                '''
            }

            post {
                always {
                    junit(
                        testResults: 'reports/pytest-results.xml',
                        allowEmptyResults: true
                    )
                }
            }
        }

        stage('SonarQube Code Analysis') {
            steps {
                script {
                    def scannerHome = tool 'SonarScanner'

                    withSonarQubeEnv('SonarQube-Server') {
                        bat """
                            "${scannerHome}\\bin\\sonar-scanner.bat"
                        """
                    }
                }
            }
        }

        stage('SonarQube Quality Gate') {
            steps {
                timeout(time: 5, unit: 'MINUTES') {
                    waitForQualityGate abortPipeline: true
                }
            }
        }

        stage('Docker Image Build') {
            steps {
                bat '''
                    docker --version

                    docker build ^
                    -t devops-daily-simulator:%BUILD_NUMBER% ^
                    -t devops-daily-simulator:latest .
                '''

                echo 'Docker image build completed successfully.'
            }
        }
    }

    post {
        success {
            echo 'SUCCESS: CI Pipeline, Quality Gate and Docker Build passed!'
        }

        failure {
            echo 'FAILURE: Pipeline failed. Check Console Output.'
        }

        always {
            echo 'Jenkins pipeline execution finished.'
        }
    }
}
