
pipeline {
    agent any

    options {
        timestamps()
        skipDefaultCheckout(true)
        buildDiscarder(logRotator(numToKeepStr: '10'))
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
                    python --version
                    python -m venv .venv-ci
                    .venv-ci\\Scripts\\python.exe -m pip install --upgrade pip
                    .venv-ci\\Scripts\\python.exe -m pip install -r requirements.txt
                '''
            }
        }

        stage('Automated Testing') {
            steps {
                bat '''
                    if not exist reports mkdir reports

                    .venv-ci\\Scripts\\python.exe -m pytest -v --junitxml=reports\\pytest-results.xml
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
    }

    post {
        success {
            echo 'CI Pipeline completed successfully!'
        }

        failure {
            echo 'CI Pipeline failed. Check console output.'
        }

        always {
            echo 'Jenkins pipeline execution finished.'
        }
    }
}
