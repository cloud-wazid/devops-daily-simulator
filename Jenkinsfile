
pipeline {
    agent any

    options {
        timestamps()
        skipDefaultCheckout(true)
        buildDiscarder(logRotator(
            numToKeepStr: '10'
        ))
    }

    environment {
        PYTHON_VENV = '.venv-ci'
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
                sh '''
                    python3 --version
                    python3 -m venv ${PYTHON_VENV}
                    ${PYTHON_VENV}/bin/pip install --upgrade pip
                    ${PYTHON_VENV}/bin/pip install -r requirements.txt
                '''
            }
        }

        stage('Automated Testing') {
            steps {
                sh '''
                    mkdir -p reports

                    ${PYTHON_VENV}/bin/python -m pytest \
                    -v \
                    --junitxml=reports/pytest-results.xml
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
            echo 'CI Pipeline failed. Check the console output.'
        }

        always {
            echo 'Jenkins pipeline execution finished.'
        }
    }
}
