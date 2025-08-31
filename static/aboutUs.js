let testimonialIndex = 0;

const testimonials = document.querySelectorAll('.testimonial');
const maxIndex = testimonials.length;

function showTestimonial() {
    testimonials.forEach((testimonial, index) => {
        testimonial.style.display = (index === testimonialIndex) ? 'block' : 'none';
    });
    testimonialIndex = (testimonialIndex + 1) % maxIndex;
}

setInterval(showTestimonial, 3000);
showTestimonial(); // Initially show the first testimonial
