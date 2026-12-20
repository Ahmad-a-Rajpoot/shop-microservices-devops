pipeline {
    agent any

    options {
        timestamps()
        skipDefaultCheckout()
        disableConcurrentBuilds()
    }

    triggers { githubPush() }

    parameters {
        booleanParam(name: 'DO_CLEANUP', defaultValue: true, description: 'Run the cleanup stage at the end')
        string(name: 'CLEANUP_DELAY_MINUTES', defaultValue: '5', description: 'Time to verify the app and monitoring before cleanup')
    }

    environment {
        // DOCKERHUB_USER is a Jenkins global variable. Without it, images go to the local registry.
        IMAGE_PREFIX   = "${env.DOCKERHUB_USER ?: 'localhost:5000'}"
        FRONTEND_IMAGE = "${IMAGE_PREFIX}/shop-frontend:${BUILD_NUMBER}"
        PRODUCT_IMAGE  = "${IMAGE_PREFIX}/shop-product-service:${BUILD_NUMBER}"
        ORDER_IMAGE    = "${IMAGE_PREFIX}/shop-order-service:${BUILD_NUMBER}"
        COMPOSE        = "docker compose -p shoptest -f docker-compose.test.yml"
    }

    stages {
        stage('Code Fetch') {
            steps {
                script {
                    def scmVars = checkout scm
                    echo "Repository : ${scmVars.GIT_URL}"
                    echo "Branch     : ${scmVars.GIT_BRANCH}"
                    echo "Commit     : ${scmVars.GIT_COMMIT}"
                }
                sh '''
                    git remote -v
                    git log -1 --pretty='%h %an: %s'
                    git status
                    echo "Checkout completed successfully"
                    rm -rf reports && mkdir -p reports/unit reports/functional
                '''
            }
        }

        stage('Code Build') {
            steps {
                script {
                    def builds = [:]
                    ['frontend', 'product-service', 'order-service'].each { svc ->
                        builds[svc] = {
                            docker.image('python:3.12-slim').inside('-e HOME=/tmp') {
                                sh """
                                    python -m venv .venv-${svc}
                                    .venv-${svc}/bin/pip install --no-cache-dir -q -r services/${svc}/requirements.txt pytest==8.3.3
                                    .venv-${svc}/bin/pip check
                                    .venv-${svc}/bin/python -m compileall -q services/${svc}
                                    echo "BUILD OK: ${svc}"
                                """
                            }
                        }
                    }
                    parallel builds
                }
            }
        }

        stage('Unit Tests') {
            steps {
                script {
                    def tests = [:]
                    ['frontend', 'product-service', 'order-service'].each { svc ->
                        tests[svc] = {
                            docker.image('python:3.12-slim').inside('-e HOME=/tmp') {
                                sh ".venv-${svc}/bin/python -m pytest services/${svc}/tests -v -p no:cacheprovider -o junit_suite_name=${svc} --junitxml=reports/unit/${svc}.xml"
                            }
                        }
                    }
                    parallel tests
                }
            }
            post {
                always { junit 'reports/unit/*.xml' }
            }
        }

        stage('Docker Images') {
            steps {
                script {
                    def version = readFile('VERSION').trim() + "-build${BUILD_NUMBER}"
                    docker.build(env.FRONTEND_IMAGE, "--build-arg APP_VERSION=${version} services/frontend")
                    docker.build(env.PRODUCT_IMAGE, "--build-arg APP_VERSION=${version} services/product-service")
                    docker.build(env.ORDER_IMAGE, "--build-arg APP_VERSION=${version} services/order-service")
                }
                sh "docker images | grep -E 'REPOSITORY|shop-'"
            }
        }

        stage('Push Images') {
            steps {
                script {
                    def push = {
                        for (tag in [env.FRONTEND_IMAGE, env.PRODUCT_IMAGE, env.ORDER_IMAGE]) {
                            def image = docker.image(tag)
                            image.push()
                            image.push('latest')
                        }
                    }
                    if (env.DOCKERHUB_USER) {
                        docker.withRegistry('https://index.docker.io/v1/', 'dockerhub') { push() }
                    } else {
                        push()
                    }
                }
            }
        }

        stage('Functional Tests') {
            steps {
                sh '''
                    $COMPOSE up -d --wait
                    docker build -q -t shop-functional-tests:latest tests/functional
                    docker run --rm --name shop-selenium --network shoptest_default --shm-size=1g \
                        -u "$(id -u):$(id -g)" -e HOME=/tmp \
                        -v "$PWD/tests/functional:/tests:ro" -v "$PWD/reports/functional:/reports" \
                        shop-functional-tests:latest \
                        pytest -v -p no:cacheprovider --junitxml=/reports/selenium.xml --html=/reports/selenium.html
                '''
            }
            post {
                always {
                    sh '$COMPOSE down -v'
                    junit 'reports/functional/selenium.xml'
                    publishHTML(target: [reportName: 'Selenium Report', reportDir: 'reports/functional',
                                         reportFiles: 'selenium.html', keepAll: true,
                                         alwaysLinkToLastBuild: true, allowMissing: true])
                    archiveArtifacts artifacts: 'reports/functional/**', allowEmptyArchive: true
                }
            }
        }

        stage('Deploy to Kubernetes') {
            steps {
                sh '''
                    if [ -z "$DOCKERHUB_USER" ]; then
                        for img in $FRONTEND_IMAGE $PRODUCT_IMAGE $ORDER_IMAGE; do minikube image load $img; done
                    fi
                    kubectl apply -f k8s/00-namespace.yaml
                    kubectl apply -f k8s/01-postgres-storage.yaml -f k8s/02-postgres.yaml
                    kubectl -n shop rollout status deployment/postgres --timeout=180s
                    for f in k8s/03-product-service.yaml k8s/04-order-service.yaml k8s/05-frontend.yaml; do
                        envsubst '$FRONTEND_IMAGE $PRODUCT_IMAGE $ORDER_IMAGE' < $f | kubectl apply -f -
                    done
                    kubectl apply -f k8s/06-hpa.yaml
                    for d in product-service order-service frontend; do
                        kubectl -n shop rollout status deployment/$d --timeout=240s
                    done
                '''
            }
        }

        stage('Deploy Monitoring') {
            steps {
                sh '''
                    kubectl apply -f monitoring/00-namespace.yaml
                    kubectl -n monitoring create configmap prometheus-config --from-file=monitoring/prometheus.yml \
                        --dry-run=client -o yaml | kubectl apply -f -
                    kubectl -n monitoring create configmap grafana-dashboards --from-file=monitoring/dashboards \
                        --dry-run=client -o yaml | kubectl apply -f -
                    kubectl apply -f monitoring/01-kube-state-metrics.yaml -f monitoring/02-prometheus.yaml -f monitoring/03-grafana.yaml
                    for d in kube-state-metrics prometheus grafana; do
                        kubectl -n monitoring rollout status deployment/$d --timeout=300s
                    done
                '''
            }
        }

        stage('Verify Deployment') {
            steps {
                sh '''
                    kubectl -n shop get deploy,svc,pods,hpa,pvc -o wide
                    kubectl get pv
                    curl -fsS --retry 10 --retry-delay 3 --retry-all-errors http://$(minikube ip):30080/health
                    echo
                    for s in frontend product-service order-service; do
                        kubectl -n shop exec deploy/frontend -- python -c "import urllib.request;print(urllib.request.urlopen('http://$s:5000/health').read().decode())"
                    done
                '''
            }
        }

        stage('Cleanup') {
            when { expression { params.DO_CLEANUP } }
            steps {
                echo "Waiting ${params.CLEANUP_DELAY_MINUTES} minute(s) for verification before cleanup"
                sleep time: params.CLEANUP_DELAY_MINUTES as Integer, unit: 'MINUTES'
                sh '''
                    kubectl delete namespace shop monitoring --ignore-not-found --timeout=180s
                    kubectl delete pv shop-postgres-pv --ignore-not-found
                    kubectl delete clusterrole,clusterrolebinding shop-prometheus shop-kube-state-metrics --ignore-not-found
                    minikube ssh -- sudo rm -rf /data/shop-postgres

                    $COMPOSE down -v --remove-orphans
                    ids=$(docker ps -aq --filter name=shop)
                    [ -z "$ids" ] || docker rm -f $ids
                    images=$(docker images --format '{{.Repository}}:{{.Tag}}' | grep -E 'shop-' || true)
                    [ -z "$images" ] || docker rmi -f $images
                    for img in $(minikube image ls | grep -E 'shop-' || true); do minikube image rm $img || true; done

                    echo "--- after cleanup ---"
                    kubectl get all,pv,pvc -A | grep -E 'shop|monitoring' || echo "no application or monitoring resources left"
                    docker ps -a --filter name=shop
                    docker images --format '{{.Repository}}:{{.Tag}}' | grep -E 'shop-' || echo "no application images left"
                '''
            }
        }
    }

    post {
        always { sh 'docker compose -p shoptest -f docker-compose.test.yml down -v >/dev/null 2>&1 || true' }
        success { echo 'Pipeline completed successfully' }
        failure { echo 'Pipeline failed: later stages were not executed' }
    }
}
