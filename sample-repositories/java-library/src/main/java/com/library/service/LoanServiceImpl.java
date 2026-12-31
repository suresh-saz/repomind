package com.library.service;

import com.library.model.Book;
import com.library.repo.BookRepository;
import org.springframework.stereotype.Service;

@Service
public class LoanServiceImpl implements LoanService {
    private final BookRepository books;

    public LoanServiceImpl(BookRepository books) {
        this.books = books;
    }

    @Override
    public Book borrow(Long bookId) {
        Book book = findBook(bookId);
        book.setAvailable(false);
        return books.save(book);
    }

    private Book findBook(Long id) {
        return books.findById(id).orElse(null);
    }
}
