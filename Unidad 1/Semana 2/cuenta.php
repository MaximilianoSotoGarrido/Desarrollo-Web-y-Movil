<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>OfiExpress - Mi cuenta</title>
  <!-- Bootstrap 5 CSS CDN -->
  <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css" rel="stylesheet">
  <!-- FontAwesome 4 CDN -->
  <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/4.7.0/css/font-awesome.min.css" rel="stylesheet">
  <!-- Estilos propios: Box Model y Flexbox -->
  <link href="css/estilos.css" rel="stylesheet">
</head>
<body class="d-flex flex-column min-vh-100 bg-light">

  <!-- Navbar Responsivo Unificado -->
  <header>
    <nav class="navbar navbar-expand-md navbar-dark bg-dark sticky-top">
      <div class="container-fluid">
        <a class="navbar-brand fw-bold text-warning" href="index.php">
          <i class="fa fa-book me-2"></i>OfiExpress
        </a>
        <button class="navbar-toggler" type="button" data-bs-toggle="collapse" data-bs-target="#mynavbar">
          <span class="navbar-toggler-icon"></span>
        </button>
        <div class="collapse navbar-collapse" id="mynavbar">
          <ul class="navbar-nav me-auto mb-2 mb-lg-0">
            <li class="nav-item">
              <a class="nav-link" href="index.php">Inicio</a>
            </li>
            <li class="nav-item dropdown">
              <a class="nav-link dropdown-toggle" href="#" id="navbarDropdown" role="button" data-bs-toggle="dropdown" aria-expanded="false">
                Empresa
              </a>
              <ul class="dropdown-menu" aria-labelledby="navbarDropdown">
                <li><a class="dropdown-item" href="empresa.php">Quiénes Somos</a></li>
                <li><a class="dropdown-item" href="empresa.php#equipo">Nuestro Equipo</a></li>
                <li><a class="dropdown-item" href="empresa.php#mision">Misión</a></li>
              </ul>
            </li>
            <li class="nav-item">
              <a class="nav-link" href="servicios.php">Servicios</a>
            </li>
            <li class="nav-item">
              <a class="nav-link" href="productos.php">Productos</a>
            </li>
            <li class="nav-item">
              <a class="nav-link" href="contacto.php">Contacto</a>
            </li>
            <li class="nav-item">
              <a class="nav-link active" href="cuenta.php">Mi cuenta</a>
            </li>
          </ul>
          <button class="btn btn-outline-warning d-none" type="button" id="btnCerrarSesion">
            <i class="fa fa-sign-out me-1"></i> Cerrar sesión
          </button>
        </div>
      </div>
    </nav>
  </header>

  <!-- Contenido Principal - Mi cuenta -->
  <main class="container py-4 flex-grow-1">
    <div class="text-center mb-4">
      <h2 class="fw-bold text-dark">Mi cuenta</h2>
      <p class="text-muted">Tus datos, tus pedidos y el estado de cada pago</p>
    </div>

    <!-- Aviso cuando no hay sesión iniciada -->
    <div id="sinSesion" class="alert alert-warning d-none">
      <i class="fa fa-lock me-2"></i>Debes iniciar sesión para ver tu cuenta.
      <a href="productos.php" class="alert-link">Ir a Productos para acceder</a>
      <div id="motivoSinSesion" class="small mt-1"></div>
    </div>

    <div class="row g-4 d-none" id="contenidoCuenta">
      <!-- Perfil del cliente (servicio clients) -->
      <div class="col-12 col-lg-4">
        <div class="panel-pedido">
          <h5 class="fw-bold mb-3"><i class="fa fa-user text-warning me-2"></i>Mis datos</h5>
          <div id="datosPerfil"></div>
        </div>
      </div>

      <!-- Pedidos con su pago (GraphQL: orders, inventory y payments) -->
      <div class="col-12 col-lg-8">
        <div class="panel-pedido">
          <h5 class="fw-bold mb-3"><i class="fa fa-list text-warning me-2"></i>Mis pedidos
            <button class="btn btn-sm btn-outline-dark ms-2" type="button" id="btnActualizar">
              <i class="fa fa-refresh me-1"></i>Actualizar
            </button>
          </h5>
          <div id="listaPedidos"></div>
        </div>
      </div>
    </div>
  </main>

  <!-- Footer Unificado -->
  <footer class="bg-dark text-white text-center py-3 mt-auto">
    <div class="container">
      <p class="mb-0"><strong>OfiExpress@2026</strong> - Venta de útiles de oficina y escolares (Caso 37)</p>
    </div>
  </footer>

  <!-- Scripts al final del documento (Regla Critica JS DOM) -->
  <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js"></script>
  <script src="js/api.js"></script>
  <script src="js/cuenta.js"></script>
</body>
</html>
