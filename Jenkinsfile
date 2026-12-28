pipeline {
    agent any

    options {
        timestamps()
        skipDefaultCheckout(true)
        disableConcurrentBuilds()
        buildDiscarder(logRotator(numToKeepStr: '10'))
    }

    parameters {
        choice(name: 'ACTION', choices: ['deploy', 'rollback'], description: 'Deploy ya rollback')
    }

    environment {
        PYTHON_PATH  = 'C:\\Users\\hp\\AppData\\Local\\Programs\\Python\\Python314\\python.exe'
        VENV_PATH    = '.venv-ci'
        DOCKER_IMAGE = 'devops-daily-simulator'
        APP_PORT     = '5050'
    }

    stages {
        stage('Git Checkout') {
            steps { checkout scm }
        }

        stage('Environment Setup') {
            when { expression { params.ACTION != 'rollback' } }
            steps {
                bat '''
                    "%PYTHON_PATH%" -m venv "%VENV_PATH%" || exit /b 1
                    "%VENV_PATH%\\Scripts\\python.exe" -m pip install -r requirements.txt || exit /b 1
                '''
            }
        }

        stage('Automated Testing') {
            when { expression { params.ACTION != 'rollback' } }
            steps {
                bat '''
                    if not exist reports mkdir reports
                    "%VENV_PATH%\\Scripts\\python.exe" -m pytest -v --junitxml=reports\\pytest-results.xml --cov=app --cov-report=xml:reports/coverage.xml --cov=app --cov-report=xml:reports/coverage.xml
                '''
            }
            post {
                always { junit testResults: 'reports/pytest-results.xml', allowEmptyResults: true }
            }
        }

        stage('SonarQube Code Analysis') {
            when { expression { params.ACTION != 'rollback' } }
            steps {
                script {
                    def scannerHome = tool 'SonarScanner'
                    withSonarQubeEnv('SonarQube-Server') {
                        bat "\"${scannerHome}\\bin\\sonar-scanner.bat\""
                    }
                }
            }
        }

        stage('SonarQube Quality Gate') {
            when { expression { params.ACTION != 'rollback' } }
            steps {
                timeout(time: 5, unit: 'MINUTES') { waitForQualityGate abortPipeline: true }
            }
        }

        stage('Docker Image Build') {
            when { expression { params.ACTION != 'rollback' } }
            steps {
                bat 'docker build -t %DOCKER_IMAGE%:%BUILD_NUMBER% -t %DOCKER_IMAGE%:latest .'
            }
        }

        stage('Docker Hub Push') {
            when { expression { params.ACTION != 'rollback' } }
            steps {
                withCredentials([usernamePassword(credentialsId: 'dockerhub-credential-1', usernameVariable: 'DH_USER', passwordVariable: 'DH_TOKEN')]) {
                    bat '''
                        @echo off
                        echo %DH_TOKEN%| docker login -u %DH_USER% --password-stdin || exit /b 1
                        docker tag %DOCKER_IMAGE%:%BUILD_NUMBER% %DH_USER%/%DOCKER_IMAGE%:%BUILD_NUMBER% || exit /b 1
                        docker tag %DOCKER_IMAGE%:latest %DH_USER%/%DOCKER_IMAGE%:latest || exit /b 1
                        docker push %DH_USER%/%DOCKER_IMAGE%:%BUILD_NUMBER% || exit /b 1
                        docker push %DH_USER%/%DOCKER_IMAGE%:latest || exit /b 1
                        docker logout
                    '''
                }
            }
        }

        stage('Blue-Green') {
            steps {
                powershell '''
                    $ErrorActionPreference = 'Continue'
                    function Check { if ($LASTEXITCODE -ne 0) { exit 1 } }

                    if (-not (docker network ls -q -f "name=simnet")) { docker network create simnet; Check }
                    if (-not (docker ps -aq -f "name=sim-proxy")) { docker run -d --name sim-proxy --restart unless-stopped --network simnet -p 8090:80 nginx:alpine; Check }
                    docker start sim-proxy; Check

                    $conf = docker exec sim-proxy cat /etc/nginx/conf.d/default.conf | Out-String
                    $live = if ($conf -match "sim-blue") { "blue" } elseif ($conf -match "sim-green") { "green" } else { "none" }
                    $new = if ($live -eq "blue") { "green" } else { "blue" }

                    if ($env:ACTION -eq "rollback") {
                        docker start "sim-$new"; Check
                    } else {
                        docker rm -f "sim-$new"
                        docker run -d --name "sim-$new" --restart unless-stopped --network simnet "$($env:DOCKER_IMAGE):$($env:BUILD_NUMBER)"; Check
                    }

                    Start-Sleep -Seconds 8
                    docker exec "sim-$new" python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:$($env:APP_PORT)/')"; Check

                    "server { listen 80; location / { proxy_pass http://sim-${new}:$($env:APP_PORT); } }" | Set-Content -Encoding ascii bg.conf
                    docker cp bg.conf sim-proxy:/etc/nginx/conf.d/default.conf; Check
                    docker exec sim-proxy nginx -s reload; Check
                    Write-Host "Live: $new (pehle: $live)"
                '''
            }
        }
    }

    post {
        success { echo "SUCCESS: ${params.ACTION} complete" }
        failure { echo 'FAILURE: Console Output check karo.' }
    }
}