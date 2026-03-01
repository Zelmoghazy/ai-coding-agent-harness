import numpy as np
import matplotlib.pyplot as plt

def mandelbrot(c, max_iter=64):
    """Calculate Mandelbrot set for a given complex number."""
    z = 0
    for n in range(max_iter):
        if abs(z) > 2:
            return n
        z = z*z + c
    return max_iter

def generate_mandelbrot(width=800, height=600, x_min=-2.0, x_max=1.0, y_min=-1.5, y_max=1.5, max_iter=64):
    """Generate Mandelbrot set image."""
    # Create coordinate arrays
    x = np.linspace(x_min, x_max, width)
    y = np.linspace(y_min, y_max, height)
    
    # Create empty image array
    image = np.empty((height, width))
    
    # Calculate Mandelbrot for each pixel
    for i in range(height):
        for j in range(width):
            c = complex(x[j], y[i])
            image[i, j] = mandelbrot(c, max_iter)
    
    return image

# Generate Mandelbrot set with 64 iterations
print("Generating Mandelbrot set...")
mandelbrot_image = generate_mandelbrot(max_iter=64)

# Create the plot
plt.figure(figsize=(10, 8))
plt.imshow(mandelbrot_image, extent=(-2, 1, -1.5, 1.5), cmap='hot', origin='lower')
plt.colorbar(label='Iterations')
plt.title('Mandelbrot Set (64 iterations)')
plt.xlabel('Real')
plt.ylabel('Imaginary')

# Save as PNG
plt.savefig('mandelbrot.png', dpi=150, bbox_inches='tight')
plt.close()

print("Mandelbrot set saved as 'mandelbrot.png'")
