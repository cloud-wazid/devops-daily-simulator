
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
        DOCKER_IMAGE = 'devops-daily-simulator'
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
                    -t %DOCKER_IMAGE%:%BUILD_NUMBER% ^
                    -t %DOCKER_IMAGE%:latest .
                '''
                echo 'Docker image build completed successfully.'
            }
        }

        stage('Docker Hub Push') {
            steps {
                withCredentials([
                    usernamePassword(
                        credentialsId: 'dockerhub-credential-1',
                        usernameVariable: 'DOCKERHUB_USERNAME',
                        passwordVariable: 'DOCKERHUB_PASSWORD'
                    )
                ]) {
                    bat '''
                        @echo off
                        setlocal

                        echo Logging in to Docker Hub...

                        echo %DOCKERHUB_PASSWORD% | docker login --username "%DOCKERHUB_USERNAME%" --password-stdin
                        if errorlevel 1 exit /b 1

                        echo Tagging Docker images...

                        docker tag %DOCKER_IMAGE%:%BUILD_NUMBER% %DOCKERHUB_USERNAME%/%DOCKER_IMAGE%:%BUILD_NUMBER%
                        if errorlevel 1 exit /b 1

                        docker tag %DOCKER_IMAGE%:latest %DOCKERHUB_USERNAME%/%DOCKER_IMAGE%:latest
                        if errorlevel 1 exit /b 1

                        echo Pushing build-number image...

                        docker push %DOCKERHUB_USERNAME%/%DOCKER_IMAGE%:%BUILD_NUMBER%
                        if errorlevel 1 exit /b 1

                        echo Pushing latest image...

                        docker push %DOCKERHUB_USERNAME%/%DOCKER_IMAGE%:latest
                        if errorlevel 1 exit /b 1

                        echo Docker Hub push completed successfully.

                        docker logout

                        exit /b 0
                    '''
                }
            }
        }
    }

    post {
        success {
            echo 'SUCCESS: CI, Testing, SonarQube, Docker Build and Docker Hub Push completed!'
        }

        failure {
            echo 'FAILURE: Pipeline failed. Check Console Output.'
        }

        always {
            echo 'Jenkins pipeline execution finished.'
        }
    }
}
